#!/usr/bin/env bash
set -euo pipefail
ACCOUNT=$(aws sts get-caller-identity --query Account --output text --region us-east-1)
BUCKET="bia-travel-classroom-state-$ACCOUNT"
if ! aws s3api head-bucket --bucket "$BUCKET" --region us-east-1 2>/dev/null; then
  aws s3api create-bucket --bucket "$BUCKET" --region us-east-1
  aws s3api put-bucket-tagging --bucket "$BUCKET" --region us-east-1 --tagging 'TagSet=[{Key=Project,Value=bia-travel-classroom}]'
fi
OWNER=$(aws s3api get-bucket-tagging --bucket "$BUCKET" --region us-east-1 --query 'TagSet[?Key==`Project`].Value | [0]' --output text)
test "$OWNER" = bia-travel-classroom
aws s3api put-public-access-block --bucket "$BUCKET" --region us-east-1 --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-versioning --bucket "$BUCKET" --region us-east-1 --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket "$BUCKET" --region us-east-1 --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
echo "State bucket: $BUCKET"
