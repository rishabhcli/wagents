# Running the Snowbank agents on AWS

One EC2 instance runs MarketGrid, ThesisLab and PositionForge as three systemd services in
**mailbox mode** (`SNOWBANK_AGENT_MODE=mailbox`). Each agent polls its Agentverse mailbox,
registers on the Almanac API and calls its data sources and Bedrock. All of that is **outbound**:
the agents' HTTP servers listen on 127.0.0.1 only, and the security group allows nothing inbound
except SSH from one address.

| item | value |
| --- | --- |
| instance | `t3.medium`, Ubuntu 24.04 LTS (amd64), 30 GB gp3, IMDSv2 required |
| region | `us-east-2` |
| inbound | TCP 22 from one IP (`/32`); nothing else |
| credentials | Bedrock through the instance role; data keys in `/etc/snowbank/secrets.env` |
| code | `/opt/snowbank` (rsynced tracked files, `uv sync --all-packages`) |
| state | `/var/lib/snowbank` = `SNOWBANK_HOME` (seeds, address book, caches, logs, audit) |
| services | `snowbank-agent@marketgrid` (8001), `@thesislab` (8002), `@positionforge` (8003) |

Files here: `bootstrap.sh` (idempotent host setup), `snowbank-agent@.service` (systemd template),
`snowbank-admin` (runs the `snowbank` CLI as the service user with the service environment),
`iam/` (trust and Bedrock policies). The deploy script is `scripts/deploy_aws.sh`.

## IAM role (Bedrock without copying AWS keys)

The instance role allows invoking Claude models and inference profiles in every region, so the
Bedrock lanes (several region/profile combinations for the same model) all work with one role.
`iam/bedrock-invoke-policy.json`, with `<account>` replaced by the account id:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "InvokeClaude",
      "Effect": "Allow",
      "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
      "Resource": [
        "arn:aws:bedrock:*::foundation-model/anthropic.claude-*",
        "arn:aws:bedrock:*:<account>:inference-profile/*"
      ]
    },
    {
      "Sid": "DiscoverModelsAndLanes",
      "Effect": "Allow",
      "Action": [
        "bedrock:ListFoundationModels",
        "bedrock:GetFoundationModel",
        "bedrock:ListInferenceProfiles",
        "bedrock:GetInferenceProfile"
      ],
      "Resource": "*"
    }
  ]
}
```

The second statement is read-only and only needed for `snowbank models discover` and lane probing.
Cross-region profiles (`us.`, `global.`) need the foundation-model permission in the destination
regions too, which the `*` region covers.

If the AWS profile in use cannot create IAM roles, use the Bedrock API key instead: set
`SNOWBANK_BEDROCK_AUTH=bearer` in `/etc/snowbank/snowbank.env` and deploy with
`--secrets FILE --with-bedrock-key`. That key only covers its own region (us-east-2), so fewer
lanes are available.

## Launch (AWS CLI, run by a person)

```bash
REGION=us-east-2
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
MYIP=$(curl -s https://checkip.amazonaws.com)/32

# role + instance profile
aws iam create-role --role-name snowbank-agents \
  --assume-role-policy-document file://deploy/aws/iam/ec2-trust-policy.json
sed "s/<account>/${ACCOUNT}/" deploy/aws/iam/bedrock-invoke-policy.json > /tmp/snowbank-bedrock.json
aws iam put-role-policy --role-name snowbank-agents --policy-name bedrock-invoke \
  --policy-document file:///tmp/snowbank-bedrock.json
aws iam create-instance-profile --instance-profile-name snowbank-agents
aws iam add-role-to-instance-profile --instance-profile-name snowbank-agents --role-name snowbank-agents

# security group: SSH from one address, nothing else inbound
VPC=$(aws ec2 describe-vpcs --region $REGION --filters Name=is-default,Values=true \
  --query 'Vpcs[0].VpcId' --output text)
SG=$(aws ec2 create-security-group --region $REGION --vpc-id "$VPC" --group-name snowbank-agents \
  --description "Snowbank agents: SSH from one IP" --query GroupId --output text)
aws ec2 authorize-security-group-ingress --region $REGION --group-id "$SG" \
  --protocol tcp --port 22 --cidr "$MYIP"

# instance
AMI=$(aws ssm get-parameter --region $REGION \
  --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id \
  --query Parameter.Value --output text)
aws ec2 run-instances --region $REGION --image-id "$AMI" --instance-type t3.medium \
  --key-name <your-key-pair> --security-group-ids "$SG" \
  --iam-instance-profile Name=snowbank-agents \
  --metadata-options HttpTokens=required,HttpEndpoint=enabled \
  --block-device-mappings 'DeviceName=/dev/sda1,Ebs={VolumeSize=30,VolumeType=gp3,Encrypted=true}' \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=snowbank-agents}]'
```

An instance profile can also be attached to a running instance with
`aws ec2 associate-iam-instance-profile --instance-id <id> --iam-instance-profile Name=snowbank-agents`.

## Order of operations

1. **Launch** the instance (above). Add a `Host snowbank` entry to `~/.ssh/config` (user `ubuntu`).
2. **Bootstrap and first deploy** from a checkout:
   `scripts/deploy_aws.sh snowbank --bootstrap --no-restart`.
   This installs uv, a uv-managed Python 3.13 in `/opt/snowbank-python`, the `snowbank` user,
   `/var/lib/snowbank`, `/etc/snowbank/{snowbank.env,secrets.env,agent-*.env}`, syncs the tracked
   files to `/opt/snowbank`, runs `uv sync --all-packages --locked`, and installs and enables the
   units. Re-running it is safe, including on a host that was prepared by hand.
3. **Secrets** (data keys only, including a write-capable `AGENTVERSE_API_KEY`):
   `scripts/deploy_aws.sh snowbank --secrets ~/.snowbank/secrets.env --no-restart`.
   Only known data-key names are copied, streamed over SSH into a 0600 file owned by `snowbank`;
   the script prints the names it installed, never the values. AWS credentials and agent seeds are
   never copied. Non-secret settings (`SNOWBANK_*`) go in `/etc/snowbank/snowbank.env`.
4. **Start**: `scripts/deploy_aws.sh snowbank`. It syncs, restarts the three units and curls each
   agent's `/health` on the host over SSH. Later deploys are the same command.
5. **Connect** each agent's mailbox (once per agent identity):
   `ssh snowbank snowbank-admin agents connect`. This POSTs the Agentverse connect request to each
   agent's own `/connect` on 127.0.0.1, exactly what the Agentverse Inspector does from a browser.
   The agent proves its identity to Agentverse and registers its profile and mailbox.
6. **Profile**: `ssh snowbank snowbank-admin agents profile` adds the starter prompts (which a
   connect does not send), the README and the metadata. Run it again after any reconnect.
7. **Addresses**: `ssh snowbank snowbank-admin agents addresses` prints each agent's address and
   Agentverse profile link. Record them in the repository from your checkout with
   `uv run snowbank agents addresses --write --set marketgrid=agent1... --set thesislab=agent1... --set positionforge=agent1...`
   and commit `config/agents.toml` (a `--write` on the host would be overwritten by the next deploy).

## Identity and seeds

Agent seeds are private keys. Each agent generates its seed on the host on first start
(`/var/lib/snowbank/agents/<product>.seed`, mode 0600) and the seed never leaves the host: the
deploy script excludes `*.seed` and `.snowbank/` in both directions, and `bootstrap.sh` never
touches `/var/lib/snowbank/agents`. Moving to a new host means new addresses unless the seed files
are moved deliberately by a person.

## Operating

```bash
ssh snowbank systemctl status 'snowbank-agent@*'
ssh snowbank journalctl -u snowbank-agent@thesislab -f
ssh snowbank curl -s http://127.0.0.1:8002/health
ssh snowbank snowbank-admin agents            # local address book on the host
ssh -L 8001:127.0.0.1:8001 snowbank           # then open the Agentverse Inspector locally
```

The agents register on the Almanac **API** only (a signed attestation, free). uAgents' default
policy would also register on the mainnet Almanac **contract**, which needs funds in the agent
wallet; that path is not used, so no wallet funds can be spent.
