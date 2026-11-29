# MTA Discord Rich Presence Companion

A small Windows companion that reads live bus information from the existing MTA Bus Time API and publishes it to Discord Rich Presence.

The companion runs on your Windows PC. Keep the Discord desktop app open while it is running.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer
- Discord desktop app running and signed in
- Access to the hosted MTA Bus Time API

## Setup

1. Open a terminal in this \`companion\` folder.
2. Create a virtual environment:

   \`\`\`powershell
   py -m venv .venv
   .\\.venv\\Scripts\\Activate.ps1
   \`\`\`

3. Install dependencies:

   \`\`\`powershell
   py -m pip install -r requirements.txt
   \`\`\`

4. Copy the example configuration:

   \`\`\`powershell
   Copy-Item config.example.json config.json
   \`\`\`

5. Open \`config.json\` and set the MTA route you want to show. The initial example uses \`Q44\`.

   - \`discord_app_id\`: your Discord application's ID
   - \`api_base_url\`: the existing hosted MTA API
   - \`route\`: the route to display, using the API route spelling (for example \`Q44\` or \`BxM1\`)

6. Start the companion:

   \`\`\`powershell
   py rpc_client.py
   \`\`\`

Press Ctrl+C to stop it.

## Artwork asset keys

The companion converts the route to a lowercase alphanumeric Discord asset key:

- \`Q1\` -> \`q1\`
- \`Q44+\` -> \`q44\`
- \`BxM1\` -> \`bxm1\`

The matching image must already be uploaded under **Discord Developer Portal → your application → Rich Presence → Art Assets**. Asset keys must match exactly.

## How it works

- Requests \`GET /api/bus/<route>\` from the hosted API.
- Uses the first live vehicle returned for that route.
- Displays the route, destination, bus fleet number (when available), status, and the most recently tracked stop as `Current Stop: <stop>`.
- Retains the last successfully tracked stop if a later refresh temporarily omits the stop name; it does not label that retained value as a newly observed update.
- Refreshes every 25 seconds.
- Does not contain or request the MTA API key.
- Does not change or interfere with the hosted Discord bot.

## Notes

This first version uses a route configured in \`config.json\`; it does not automatically detect which bus you are physically riding. Automatic trip/bus selection can be added separately once the selection method is decided.

If Discord is closed, the companion logs that RPC is unavailable and retries on the next polling cycle.
