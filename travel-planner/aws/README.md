# Travel Planner on AWS

The Vite frontend runs on Amplify. One FastAPI container runs on one EKS worker.
RAG and Chroma stay inside that backend, with one encrypted persistent disk.

No custom domain is required. Amplify provides the website HTTPS address.
CloudFront provides an API HTTPS address and reaches the internal load balancer
over a private VPC connection. This extra API distribution avoids buying a
domain and issuing a custom certificate. No SI100X DNS records are changed.

## Files to teach

| File | Job |
|---|---|
| `cluster.tf` | Network, one worker, required Kubernetes add-ons |
| `hosting.tf` | Amplify, ECR, and the settings secret |
| `api.tf` | Internal load balancer and generated API HTTPS |
| `budget.tf` | Actual AWS budget, email thresholds, SNS topic |
| `backend.yaml` | Disk, backend Deployment, Service, load-balancer binding |
| `deploy-backend.sh` | Install the controller, mount settings, deploy backend |
| `publish-frontend.py` | Upload the already-built Vite files to Amplify |
| `off.sh` | Delete the classroom app, disk, and infrastructure |
| `automation/` | One-time GitHub role setup, outside the disposable stack |

The large controller IAM JSON is AWS's published policy for controller v3.7.1.
It is supporting configuration, not a custom agent framework.

## First setup

Use AWS CLI, Terraform 1.10+, Docker, kubectl, Helm 3, Python 3, and Node 22.
Authenticate AWS locally. GitHub Actions uses OIDC and stores no AWS access keys.
Run the commands from the `travel-planner` folder.

```sh
bash aws/setup-state.sh
export TF_STATE_BUCKET="bia-travel-classroom-state-YOUR_ACCOUNT_ID"
export TF_VAR_budget_email="YOUR_NOTIFICATION_EMAIL"
terraform -chdir=aws init -backend-config="bucket=$TF_STATE_BUCKET" -backend-config=key=travel-planner/terraform.tfstate -backend-config=region=us-east-1 -backend-config=use_lockfile=true
terraform -chdir=aws validate
terraform -chdir=aws plan
terraform -chdir=aws apply
```

The first apply creates billable resources. Public worker subnets avoid a NAT
gateway charge. Worker security groups are not open for SSH or direct app access.
The infrastructure settings default to Mumbai and one ARM64 worker.
Use credentials that Terraform can read; a `credential_process` AWS profile can
refresh AWS CLI login credentials during a long apply. Do not paste AWS keys
into a Terraform file.

Upload the existing private project `.env` to the new settings secret:

```sh
aws secretsmanager put-secret-value --region ap-south-1 --secret-id "$(terraform -chdir=aws output -raw settings_secret)" --secret-string file://.env
```

Build and push the ARM64 backend image to the ECR address from Terraform, then:

```sh
bash aws/deploy-backend.sh YOUR_ECR_IMAGE_ADDRESS
npm --prefix frontend ci
npm --prefix frontend run build
python3 aws/publish-frontend.py
terraform -chdir=aws output frontend_url
```

The cloud document volume starts empty unless you copy your existing classroom
library. The local Docker and laptop libraries are separate. Uploads append to
the existing RAG store; this deployment does not change its indexing behavior.

## Connect GitHub Actions once

The repository needs a shared GitHub OIDC provider in AWS. Reuse an existing one.
After applying the main stack, generate a policy for its resource ARNs and create
the separate automation role. Set `github_subject_prefix` if using another repo.
Read its exact value with `gh api repos/OWNER/REPO/actions/oidc/customization/sub`;
this repository uses GitHub's immutable subject format with repository IDs.

```sh
python3 aws/automation/make-permissions.py
terraform -chdir=aws/automation init -backend-config="bucket=$TF_STATE_BUCKET" -backend-config=key=automation/terraform.tfstate -backend-config=region=us-east-1 -backend-config=use_lockfile=true
terraform -chdir=aws/automation apply
terraform -chdir=aws/automation output role_arn
```

The automation Terraform also grants that role Kubernetes access through an EKS
access entry. This is access to this classroom cluster, not AWS administrator
access. Refresh this automation stack after recreating the main infrastructure.

Set repository variables `TRAVEL_CLASSROOM_STATE_BUCKET` and
`TRAVEL_CLASSROOM_ROLE_ARN`. The workflow uses the `travel-planner-classroom`
GitHub environment. Pushes run checks. In Actions, run **Travel Planner AWS
Classroom** with **deploy** to build and release the app.

The workflow reads existing Terraform infrastructure; it does not silently
recreate a deleted cluster on every code push. After Off, apply the main stack
again and refresh the automation permissions before the next class.

## The Off button

In the same workflow select branch **codex/travel-planner-aws-classroom** and
choose **off**. Until this PR is merged, choose that branch for Deploy too.
It deletes the namespace and its document
volume, waits for disk removal, then runs Terraform destroy. Local alternative:

```sh
bash aws/off.sh
```

This deletes cloud uploads. AWS cleanup can take several minutes. The reusable
GitHub role and small private state bucket remain so Actions can finish and the
next class can reuse them. SI100X and other projects are outside this state.

## Costs and budget alerts

The default budget is **$30/month for the entire account**, including other apps.
AWS Budgets sends email and SNS notifications above 50%, 80%, and 100%. Email
verification may be required by AWS. Alerts are delayed notifications and do
not stop resources. OpenAI usage is billed separately.

`cost-estimate.json` records the checked regional baseline. At the recorded
rates, EKS + the worker + ALB + one public IPv4 address total about **$0.15/hour**
or **$3.63 for 24 hours**, before storage, capacity-unit usage, requests, transfer,
logs, taxes, and model usage. These are estimates, not a fixed bill or cap.

The browser presentation is in the BIA `presentations` folder and includes the
actual Terraform, workflow, Kubernetes, and budget snippets.
