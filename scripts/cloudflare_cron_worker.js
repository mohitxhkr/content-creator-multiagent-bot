/**
 * Optional 100% Free Cloudflare Worker Cron Trigger (100% reliable alternative to GitHub native cron queue).
 * Deploy inside Cloudflare Workers -> Triggers -> Cron Triggers (`20 14 * * *` = 19:50 IST daily, ready for 20:00 IST release),
 * with Secret variable `GH_PAT` (fine-grained GitHub token with Actions: Read & Write for this repo).
 */
export default {
  async scheduled(event, env, ctx) {
    const url =
      "https://api.github.com/repos/mohitxhkr/content-creator-multiagent-bot/actions/workflows/daily_horror_pipeline.yml/dispatches";
    const resp = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_PAT}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "Cloudflare-Horror-Scheduler",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ref: "main",
        inputs: { publish_mode: "scheduled" },
      }),
    });
    if (!resp.ok) {
      throw new Error(`GitHub dispatch failed (${resp.status}): ${await resp.text()}`);
    }
  },
};
