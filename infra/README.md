# infra (AWS mode)

Terraform for running the lab and the agent runner on AWS: VPC, ECS Fargate, ElastiCache, RDS, CloudWatch alarms, EventBridge → SQS, and a read-only IAM role for the agent.

**Status:** not started (Phase 7 in `docs/PLAN.md`). Maintained by the repo owner.

## Cost warning
AWS mode costs money (Fargate, RDS, ElastiCache, NAT gateways, public IPv4). Before you `apply`:
- set an AWS Budget alert,
- use the smallest sizes and a single AZ,
- avoid NAT gateways where possible,
- run `terraform destroy` at the end of every session.
