# FourthDahn release and rollback runbook

## Preconditions

- Verify the correct GitHub repository, Render service, target branch, and commit.
- Keep production secrets in the hosting provider. CI requires no production credentials.
- Require all three named GitHub checks on the production branch: **API checks**, **Web checks and production build**, and **Container smoke test**. Verify the rule is actually enabled in repository settings.
- Confirm the live Render service uses checks-pass automatic deployments, or disable auto-deploy and use a controlled manual deployment. A YAML change alone does not prove the hosting settings are active.
- Review dependency updates and any database or configuration changes before merge. No unattended merges or paid infrastructure changes are authorized by this procedure.

## Prepare and verify

1. Open a PR against the intended branch and wait for all CI checks. Resolve audit failures, lock mismatches, failed tests, or container smoke failures before merging.
2. Record the candidate commit SHA, the current healthy production commit/deploy ID, and the relevant test run URL. Confirm an eligible prior deployment is retained in Render.
3. For database changes, verify a restorable backup and migration/rollback plan before merging. The current deployment only uses the optional reference-statistics cache, but future account and billing data will require separate protection.
4. Merge only after review and explicit release approval. If checks-pass auto-deploy is enabled, the merge may start deployment immediately.
5. In Render, verify the deployed SHA and successful health status. Check the public homepage, privacy page, and health endpoint. Exercise a read-only Sleeper league lookup using a permitted test league, and verify key roster/history views. Review logs for elevated errors and unexpected external requests.
6. Record the outcome and the healthy deploy ID. Keep the previous known-good deploy available until the release is accepted.

## Rollback

1. Stop or disable auto-deploy if necessary to prevent the bad revision from redeploying.
2. In the Render dashboard, open the service's Deploys page and choose Rollback on the last eligible healthy deploy. Confirm the target commit and deploy ID.
3. If no retained rollback exists, use the dashboard to redeploy the previously recorded known-good commit. Review any persistent state compatibility first.
4. Confirm the service returns healthy and repeat the smoke checks. Record the incident and the rollback result.
5. Revert or repair the offending code via a reviewed PR. Keep auto-deploy disabled until the fix is verified and approved.
6. Restore the normal deploy policy only after confirming the production revision and state.

Render documents dashboard rollback and its automatic-deploy behavior at https://render.com/docs/rollbacks. Rollback of application code does not automatically reverse data migrations or configuration edits.

## Dependency monitoring

Weekly GitHub Actions verification re-scans the default branch and runs regression and container checks. Dependabot proposes updates for Python, npm, GitHub Actions and Docker base images. Review these PRs, reconcile both Python locks, and rerun all checks before merging. No automatic merge or production deployment is performed by the scheduled scan itself. Dependabot and scheduled workflow activation require the configuration on the default branch and enabled repository features.

This runbook describes the intended procedure; it has not been exercised against the live service.
