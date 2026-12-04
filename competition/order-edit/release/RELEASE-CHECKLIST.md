# Completing the Halo submission

The organizer’s extended deadline is December 13 at 11:59 p.m. Pacific, which is **Monday, December 14 at 12:59 p.m. Karachi time**. Aim to complete the public steps before December 14. [Participant guide](https://whitecircle.notion.site/Halo-Competition-Participant-Guide-426c3dbe979081339184c8e3efef870d) · [Submission guide](https://whitecircle.notion.site/How-to-submit-426c3dbe979081f7af37c3387c946dd8)

## GitHub approvals

1. Authorize GitHub CLI for your competition account.
2. Run Start-HaloSetup.ps1 in your own PowerShell window. It invokes White Circle’s setup script to create the private work repo and public Halo fork. Accept the repo names and choose **Only select repositories** when the Halo GitHub App opens. Select the two competition repos.
3. Confirm that you read the terms and competition README, know the updated cutoff and how the app records work, and agree to the submission requirements. Confirm the team setup if applicable. Record the GitHub handle and date in the acknowledgment section.
4. Push the verified project and draft manifest to the private repo first. Preserve the base commit and branch created by official setup. Keep the private repo private. [Terms](https://whitecircle.com/halo/competition/terms) · [Competition README](https://github.com/whitecircle/halo/tree/competition)

## Model, dataset and writeup

1. Use the prepared release folders to create the Hugging Face model, dataset and Static Space. Hugging Face Jobs credit activation and permission to upload to the Hub are separate steps. Use a token with the necessary write access through a local Hugging Face sign-in. Keep the token out of Git and chat.
2. Verify the model card, dataset card and Space. Open each in a signed-out browser after publication. Record the public URLs in the manifest.
3. Publish the required X post from your account and provide the post link for the manifest. The proposed text is in X-DRAFT.md.

## Final push

Fill the checkpoint, data, eval data, Space, and X URLs. Add any approved, sanitized coding-session export if seeking a prize that requires it. The supplied trace file contains the two models’ measured order conversations. Keep private agent sessions and credential history out of the submission.

Set final_review to true only when ready to submit. Commit both competition files and push that identical commit to the private branch and public fork before the cutoff. Verify the two branch tips match.
