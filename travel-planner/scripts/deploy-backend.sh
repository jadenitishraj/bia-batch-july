#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
IMAGE=${1:?Pass the ECR image address}
REGION=$(terraform -chdir=terraform output -raw region)
CLUSTER=$(terraform -chdir=terraform output -raw cluster_name)
VPC=$(terraform -chdir=terraform output -raw vpc_id)
TARGET_GROUP=$(terraform -chdir=terraform output -raw target_group)
SETTINGS=$(terraform -chdir=terraform output -raw settings_secret)
aws eks update-kubeconfig --name "$CLUSTER" --region "$REGION" --alias "$CLUSTER"
kubectl --context "$CLUSTER" create namespace "$CLUSTER" --dry-run=client -o yaml | kubectl --context "$CLUSTER" apply -f -

helm repo add eks https://aws.github.io/eks-charts --force-update
helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller \
  --version 3.7.1 --namespace kube-system --kube-context "$CLUSTER" \
  --set clusterName="$CLUSTER" --set region="$REGION" --set vpcId="$VPC" --wait --timeout 5m

SETTINGS_FILE=$(mktemp)
MANIFEST=$(mktemp)
trap 'rm -f "$SETTINGS_FILE" "$MANIFEST"' EXIT
chmod 600 "$SETTINGS_FILE"
aws secretsmanager get-secret-value --secret-id "$SETTINGS" --region "$REGION" --query SecretString --output text > "$SETTINGS_FILE"
kubectl --context "$CLUSTER" -n "$CLUSTER" create secret generic travel-planner-settings \
  --from-file=.env="$SETTINGS_FILE" --dry-run=client -o yaml | kubectl --context "$CLUSTER" -n "$CLUSTER" apply -f -
export IMAGE TARGET_GROUP MANIFEST
python3 - <<'PY'
import os
from pathlib import Path
text = Path('kubernetes/aws-backend.yaml').read_text()
text = text.replace('__IMAGE__', os.environ['IMAGE']).replace('__TARGET_GROUP__', os.environ['TARGET_GROUP'])
Path(os.environ['MANIFEST']).write_text(text)
PY
kubectl --context "$CLUSTER" -n "$CLUSTER" apply -f "$MANIFEST"
kubectl --context "$CLUSTER" -n "$CLUSTER" rollout restart deployment/travel-planner-backend
kubectl --context "$CLUSTER" -n "$CLUSTER" rollout status deployment/travel-planner-backend --timeout=8m
