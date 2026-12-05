# Travel Planner: two containers on your laptop

The frontend and backend have separate Dockerfiles, images, and Kubernetes
Deployments. The frontend forwards `/api` requests to the backend Service.
The app's existing Python and browser code stays the same.

The frontend build leaves Node and Vite behind and serves the finished files
with Nginx. The backend build uses a compiler for the BM25 library, then copies
the installed Python libraries into its runtime image without the compiler.

Run these commands from the `travel-planner` folder. Keep the existing private
`.env` there; it is passed at runtime and excluded from both images.

On this Mac, if the terminal cannot find Docker:

```sh
export PATH="/Applications/Docker.app/Contents/Resources/bin:$PATH"
```

## First: run with Docker

```sh
docker compose up --build -d
docker compose ps
```

Open http://localhost:15174. The backend is also available on port 18002.
This keeps the existing non-Docker app on ports 5174 and 8002 separate.
The first build downloads Python and Node dependencies; later builds reuse them.

From the existing local Python environment, check the five quick guardrail cases
through the frontend's API proxy:

```sh
.venv/bin/python backend/red_team/red_team.py --quick --base-url http://127.0.0.1:15174
```

```sh
docker compose logs -f
docker compose down
```

Docker volumes preserve this demo's uploaded documents between starts. They are
separate from the existing library on your laptop; upload documents in this copy.
Stopping containers preserves those volumes. Adding `--volumes` to `down`
deletes the Docker demo's uploaded documents.

## Then: run with Docker Desktop Kubernetes

In Docker Desktop, open the **Kubernetes** view, select **Create cluster**, and
choose **kubeadm** for this single-node lesson. Docker Desktop manages it; no separate
Minikube installation is needed. Wait until the node is Ready.
Build the two images first with `docker compose build`.
Every command below targets only Docker Desktop.

```sh
kubectl --context docker-desktop get nodes
kubectl --context docker-desktop create namespace travel-planner-local
kubectl --context docker-desktop -n travel-planner-local create secret generic travel-planner-settings --from-file=.env=.env
kubectl --context docker-desktop -n travel-planner-local apply -f kubernetes/backend.yaml -f kubernetes/frontend.yaml
kubectl --context docker-desktop -n travel-planner-local get pods
kubectl --context docker-desktop -n travel-planner-local port-forward service/travel-planner-frontend 15175:80
```

Leave port forwarding running and open http://localhost:15175.
The mounted Secret gives the backend its `.env` without putting keys in YAML.
Kubernetes stores uploads in a separate persistent volume, initially empty.
The local images must be available to Docker Desktop's Kubernetes image store;
if a Pod reports `ErrImageNeverPull`, inspect its Events and the image-store
settings before proceeding. No cloud registry is configured in this lesson.

In `kubernetes/frontend.yaml`, change `replicas: 1` to `replicas: 2`, apply the
file again, and inspect Pods. Keep one backend because its document store is a
local database. This demonstrates application copies, not extra physical Macs.

```sh
kubectl --context docker-desktop -n travel-planner-local apply -f kubernetes/frontend.yaml
kubectl --context docker-desktop -n travel-planner-local get deployments,pods,services
```

## Remove the Kubernetes demo

```sh
kubectl --context docker-desktop delete namespace travel-planner-local
```

This removes its Pods, Services, Secret, and document volume. Save any needed
demo uploads first. It does not remove the source code or Docker Compose volumes.
Local hosting has no AWS charge; real model calls still use your API account.

## AWS classroom deployment

The frontend runs on Amplify. The backend, RAG, and Chroma run together on one
EKS worker with an encrypted document disk. The existing classroom site is
https://classroom.d2dmn3ecfg32wd.amplifyapp.com.

Each deployment concern has one place:

| Concern | File |
|---|---|
| AWS infrastructure | `terraform/main.tf` |
| Cloud Kubernetes configuration | `kubernetes/aws-backend.yaml` |
| Backend release | `scripts/deploy-backend.sh` |
| Frontend release | `scripts/publish-frontend.py` |
| Cloud cleanup | `scripts/off.sh` |
| Private Terraform state bucket | `scripts/setup-state.sh` |
| Reusable GitHub permissions | `scripts/setup-github.py` |
| Checks, Deploy, and Off controls | `../.github/workflows/travel-planner-aws.yml` |

The single Terraform file has numbered sections for settings, the cluster,
permissions, hosting, API HTTPS, budget alerts, and outputs. The adjacent hidden
lock file records provider versions. Terraform creates its hidden cache folder
when initialized; those downloaded files are not additional lesson source.

### First setup

Use AWS CLI, Terraform 1.10+, Docker, kubectl, Helm 3, Node 22, and Python 3.
Run from `travel-planner` with an authenticated AWS account. Terraform needs a
credential source it understands, such as a refreshing credential-process profile.

```sh
bash scripts/setup-state.sh
export TF_STATE_BUCKET="bia-travel-classroom-state-YOUR_ACCOUNT_ID"
export TF_VAR_budget_email="YOUR_NOTIFICATION_EMAIL"
terraform -chdir=terraform init -backend-config="bucket=$TF_STATE_BUCKET" -backend-config=key=travel-planner/terraform.tfstate -backend-config=region=us-east-1 -backend-config=use_lockfile=true
terraform -chdir=terraform plan
terraform -chdir=terraform apply
```

Apply creates billable resources. The default region is Mumbai, with one ARM64
worker and no NAT gateway. CloudFront provides a generated API HTTPS address and
connects privately to the internal load balancer, so no custom domain is required.
No SI100X DNS records are involved.

Upload the existing private settings file and set up the reusable GitHub role:

```sh
aws secretsmanager put-secret-value --region ap-south-1 --secret-id "$(terraform -chdir=terraform output -raw settings_secret)" --secret-string file://.env
python3 scripts/setup-github.py
```

The GitHub setup helper reuses the account's existing GitHub OIDC provider and
configures a role limited to the classroom resources. It also grants Kubernetes
access to this cluster. The helper uses the repository's exact GitHub identity;
there are no saved AWS access keys. This reusable role stays outside the app's
Terraform cleanup, so GitHub can finish switching the app off.

Set repository variables `TRAVEL_CLASSROOM_STATE_BUCKET` and
`TRAVEL_CLASSROOM_ROLE_ARN`. They are already configured for this deployment.
The workflow uses the `travel-planner-classroom` GitHub environment.

### Checks and releases

Relevant pull requests and pushes run frontend ESLint, four browser tests, the
frontend build, all backend unit tests inside the actual Docker image, and
Terraform formatting and validation. Browser tests use fake API responses.
Backend tests run with networking disabled, so they cannot call paid models.
These automated tests complement the real online demo checks.

In GitHub Actions open **Travel Planner AWS Classroom**, select branch
**codex/travel-planner-aws-classroom**, and choose **deploy**. It builds an ARM64
backend image, pushes it to ECR, releases it to EKS, then publishes the frontend
to Amplify. Pull requests do not deploy or create AWS resources.

For a manual release after building and pushing an ARM64 image:

```sh
bash scripts/deploy-backend.sh YOUR_ECR_IMAGE_ADDRESS
npm --prefix frontend ci
npm --prefix frontend run build
python3 scripts/publish-frontend.py
```

The document disk survives Pod replacement. Keep one backend replica while the
application uses its embedded local database. Chat history remains in browser
memory. The cloud classroom library currently contains the copied 11 sources
and 95 chunks; new deployments begin empty unless you migrate or upload documents.

### The Off control and costs

In that same GitHub workflow choose **off**, or run:

```sh
bash scripts/off.sh
```

Off deletes the app namespace and its document disk, waits for disk removal, and
runs Terraform destroy. It deletes cloud uploads. AWS cleanup can take several
minutes. The reusable GitHub role and private state bucket remain; SI100X stays
outside this classroom setup. After Off, apply the infrastructure and run the
GitHub setup helper again before the next release.

The real budget is **$30 per month across the entire AWS account**. Notifications
go to email and SNS above 50%, 80%, and 100%. Email delivery has not been triggered
as a test. Alerts can be delayed and do not stop resources. OpenAI usage is separate.

At Mumbai rates checked on 5 December 2026, the baseline for EKS, one worker,
ALB, and one public IPv4 address is about **$0.1513/hour**, or **$3.63/day** before
storage, capacity units, requests, transfer, logs, taxes, and model charges.
See [AWS EKS pricing](https://aws.amazon.com/eks/pricing/),
[EC2 pricing](https://aws.amazon.com/ec2/pricing/on-demand/), and
[load-balancer pricing](https://aws.amazon.com/elasticloadbalancing/pricing/).

The beginner presentation lives in `../presentations/deployment_cost_control.html`.
