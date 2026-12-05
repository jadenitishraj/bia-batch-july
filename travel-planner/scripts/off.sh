#!/usr/bin/env bash
# This removes the classroom deployment AND its uploaded documents.
set -euo pipefail
cd "$(dirname "$0")/.."
CLUSTER=$(terraform -chdir=terraform output -raw cluster_name)
REGION=$(terraform -chdir=terraform output -raw region)
aws eks update-kubeconfig --name "$CLUSTER" --region "$REGION" --alias "$CLUSTER"
VOLUMES=$(kubectl --context "$CLUSTER" -n "$CLUSTER" get pvc --ignore-not-found -o jsonpath='{.items[*].spec.volumeName}')
kubectl --context "$CLUSTER" delete namespace "$CLUSTER" --ignore-not-found --wait=true --timeout=5m
for VOLUME in $VOLUMES; do
  kubectl --context "$CLUSTER" wait --for=delete "pv/$VOLUME" --timeout=5m
done
kubectl --context "$CLUSTER" delete storageclass bia-travel-classroom-gp3 --ignore-not-found
terraform -chdir=terraform destroy -auto-approve -input=false
