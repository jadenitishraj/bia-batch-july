# Classroom deployment checks

Verified on 5 December 2026 in Mumbai.

- Live website: https://classroom.d2dmn3ecfg32wd.amplifyapp.com
- API HTTPS: https://d1bugw11t80l0g.cloudfront.net
- Health, real flight planning, document retrieval, and two-turn chat returned HTTP 200.
- Chat correctly remembered Singapore and four days.
- All five quick guardrail cases passed through the public frontend address.
- Browser greeting, policy rejection, and chat view passed with no page errors.
- The migrated library contains 11 sources and 95 chunks, preserved after replacing the Pod.
- Terraform reported no infrastructure drift.
- The complete GitHub release succeeded: https://github.com/jadenitishraj/bia-batch-july/actions/runs/47469465083 (OIDC login, image build/push, EKS rollout, Amplify publish).
- AWS Budgets lists actual-spend notifications at 50%, 80%, and 100% of the $30 monthly account-wide budget. Email delivery was not triggered as a test.
- The destroy plan lists 66 classroom resources and no SI100X references. Destructive permissions were simulated for the principal resource types. Off was not executed because this deployment is intentionally online.
- SI100X remained running and unchanged.

Select branch `codex/travel-planner-aws-classroom` in the **Travel Planner AWS Classroom** workflow, then choose **off** to remove the classroom deployment and its cloud documents. The private state bucket and reusable automation role remain.

The estimated baseline is about $0.15/hour, before storage, usage, taxes, and OpenAI charges. A budget alert does not stop resources or cap spending.
