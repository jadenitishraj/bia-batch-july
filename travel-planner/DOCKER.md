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
kubectl --context docker-desktop -n travel-planner-local apply -f kubernetes/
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
