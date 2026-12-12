"""Set up GitHub's reusable AWS role, separate from the disposable app."""
import json
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1] / 'terraform'
state = json.loads(subprocess.check_output(['terraform', f'-chdir={root}', 'state', 'pull'], text=True))
resources = [i['attributes'] for r in state['resources'] if r['mode'] == 'managed' for i in r.get('instances', [])]
arns = sorted({r['arn'] for r in resources if isinstance(r.get('arn'), str)})
account = subprocess.check_output(['aws', 'sts', 'get-caller-identity', '--query', 'Account', '--output', 'text'], text=True).strip()
region = subprocess.check_output(['terraform', f'-chdir={root}', 'output', '-raw', 'region'], text=True).strip()
name = subprocess.check_output(['terraform', f'-chdir={root}', 'output', '-raw', 'cluster_name'], text=True).strip()
prefix = f'arn:aws:ec2:{region}:{account}:'
ec2 = [a for a in arns if a.startswith(prefix)]
# Default network resources have IDs but do not all expose an ARN in state.
for r in resources:
    for key, kind in [('vpc_id', 'vpc'), ('subnet_id', 'subnet'), ('route_table_id', 'route-table'), ('default_network_acl_id', 'network-acl'), ('default_route_table_id', 'route-table'), ('default_security_group_id', 'security-group')]:
        if r.get(key):
            ec2.append(prefix + kind + '/' + r[key])
statements = []


def allow(actions, targets):
    if targets:
        statements.append({'Effect': 'Allow', 'Action': actions, 'Resource': sorted(set(targets))})


allow(['ec2:Describe*', 'eks:Describe*', 'eks:List*', 'elasticloadbalancing:Describe*', 'cloudfront:Get*', 'cloudfront:List*', 'iam:Get*', 'iam:List*', 'logs:Describe*', 'logs:List*', 'logs:Get*', 'ecr:GetAuthorizationToken'], ['*'])
allow(['ssm:GetParameter', 'ssm:GetParameters'], [f'arn:aws:ssm:{region}::parameter/aws/service/*'])
allow(['ec2:Delete*', 'ec2:DetachInternetGateway', 'ec2:DisassociateRouteTable', 'ec2:Revoke*', 'ec2:Authorize*', 'ec2:CreateNetworkAclEntry', 'ec2:ReplaceNetworkAclEntry'], ec2)
allow(['eks:Delete*', 'eks:DisassociateAccessPolicy', 'eks:UpdateClusterConfig'], [f'arn:aws:eks:{region}:{account}:*/{name}*'])
allow(['elasticloadbalancing:Delete*', 'elasticloadbalancing:Modify*'], [a for a in arns if ':elasticloadbalancing:' in a])
allow(['cloudfront:UpdateDistribution', 'cloudfront:DeleteDistribution', 'cloudfront:DeleteVpcOrigin'], [a for a in arns if ':cloudfront:' in a])
allow(['iam:DeleteRole', 'iam:DeleteRolePolicy', 'iam:DetachRolePolicy', 'iam:DeletePolicy', 'iam:DeletePolicyVersion', 'iam:DeleteOpenIDConnectProvider'], [a for a in arns if ':iam:' in a])
allow(['logs:DeleteLogGroup'], [a + ':*' if not a.endswith(':*') else a for a in arns if ':logs:' in a])
allow(['ecr:*'], [a for a in arns if ':ecr:' in a])
apps = [a for a in arns if ':amplify:' in a]
allow(['amplify:*'], apps + [a + '/*' for a in apps])
allow(['secretsmanager:GetSecretValue', 'secretsmanager:DescribeSecret', 'secretsmanager:DeleteSecret'], [a for a in arns if ':secretsmanager:' in a])
allow(['sns:*'], [a for a in arns if ':sns:' in a])
allow(['budgets:ViewBudget', 'budgets:ModifyBudget', 'budgets:ListTagsForResource'], [f'arn:aws:budgets::{account}:budget/{name}'])
bucket = f'arn:aws:s3:::{name}-state-{account}'
allow(['s3:ListBucket', 's3:GetBucketLocation'], [bucket])
allow(['s3:GetObject', 's3:PutObject', 's3:DeleteObject'], [bucket + '/travel-planner/*'])
policy = {'Version': '2012-10-17', 'Statement': statements}

def aws(service, *args):
    result = subprocess.check_output(['aws', service, *args, '--region', region, '--output', 'json'], text=True)
    return json.loads(result) if result.strip() else {}


# GitHub supplies the exact repository subject, including immutable IDs.
repository = subprocess.check_output(['gh', 'repo', 'view', '--json', 'nameWithOwner', '--jq', '.nameWithOwner'], text=True).strip()
subject = json.loads(subprocess.check_output(['gh', 'api', f'repos/{repository}/actions/oidc/customization/sub'], text=True))
subject_prefix = subject.get('sub_claim_prefix', f'repo:{repository}')
role_name = name + '-github'
trust = {'Version': '2012-10-17', 'Statement': [{
    'Effect': 'Allow', 'Principal': {'Federated': f'arn:aws:iam::{account}:oidc-provider/token.actions.githubusercontent.com'},
    'Action': 'sts:AssumeRoleWithWebIdentity', 'Condition': {'StringEquals': {
        'token.actions.githubusercontent.com:aud': 'sts.amazonaws.com',
        'token.actions.githubusercontent.com:sub': subject_prefix + ':environment:travel-planner-classroom',
    }},
}]}
roles = aws('iam', 'list-roles')['Roles']
if any(role['RoleName'] == role_name for role in roles):
    aws('iam', 'update-assume-role-policy', '--role-name', role_name, '--policy-document', json.dumps(trust))
else:
    aws('iam', 'create-role', '--role-name', role_name, '--assume-role-policy-document', json.dumps(trust))
aws('iam', 'put-role-policy', '--role-name', role_name, '--policy-name', 'classroom-deploy-and-off', '--policy-document', json.dumps(policy))
role_arn = f'arn:aws:iam::{account}:role/{role_name}'
entries = aws('eks', 'list-access-entries', '--cluster-name', name)['accessEntries']
if role_arn not in entries:
    aws('eks', 'create-access-entry', '--cluster-name', name, '--principal-arn', role_arn)
aws('eks', 'associate-access-policy', '--cluster-name', name, '--principal-arn', role_arn,
    '--policy-arn', 'arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy', '--access-scope', 'type=cluster')
print('Reusable GitHub role configured:', role_arn)
