# AI clients & MCP

WavePilot exposes a Streamable HTTP MCP endpoint at `/mcp`. AI clients and browsers operate the same server state. The server implements receiver, VFO, spectrum, recording, presets, scanning, Scout and status tools.

MCP is the client integration boundary; it is not an OpenAI-only model API. Compatible clients can include ChatGPT, Claude tools and Gemini CLI. The optional **in-dashboard API provider remains OpenAI only**. No Anthropic or Google API-key configuration is added to WavePilot.

## Client support and verification

| Client/path | Connection pattern | Verification boundary |
| --- | --- | --- |
| ChatGPT | Remote HTTPS MCP with OAuth; supported client metadata/DCR flows | The original deployment was connected through ChatGPT. Public-edition OAuth/SDK tests cover the server protocol. |
| Claude web connectors | Remote HTTPS MCP, OAuth and the client's declared cloud callback | The documented Claude callback is covered by a local registration/code/token/tool round-trip. An actual Claude-account connection has not been tested here. |
| Claude Code | Streamable HTTP MCP and browser OAuth, potentially a loopback callback | Native loopback authorization is tested at server-protocol level. Follow current Claude Code instructions. |
| Gemini CLI | `httpUrl` Streamable HTTP transport with OAuth discovery/DCR | Native loopback authorization is tested at server-protocol level. An actual Gemini CLI session has not been tested here. |
| Gemini Apps | Custom MCP app support where available to the account/developer mode | Account, rollout and platform requirements vary; do not assume consumer Gemini has universal connector access. |

The server accepts exactly registered HTTPS redirect URIs and native-client HTTP loopback callbacks. PKCE, exact URI/resource matching, user approval and live account roles still apply. Metadata documents are fetched only from explicitly supported provider domains; other clients can use DCR/pre-registration.

![Shared receiver architecture](assets/ai-workflow.svg)

## What you need

- A working normal-mode WavePilot account.
- A supported ChatGPT account/workspace with custom MCP connection access, or another compatible MCP client.
- A stable HTTPS endpoint for public remote access, or a supported Secure MCP Tunnel for private access.

ChatGPT capabilities and account availability can change. Follow the current [OpenAI connection documentation](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt).

## Public HTTPS connection

First follow [Internet access](internet-access.md). Set the application's `ORIGIN` to its exact public HTTPS origin, restart your own workstation, and check that the dashboard opens there.

Add the server in ChatGPT's supported custom MCP connection settings using:

```text
https://radio.example.com/mcp
```

Choose OAuth where offered. Sign in with your WavePilot account and approve the requested access. OAuth discovery, ChatGPT client metadata documents, PKCE and refresh-token rotation are implemented. Full and Viewer account roles still apply.

The `.example.com` hostname is a documentation placeholder. Use your own endpoint; no endpoint operated by the author is included.

## Private MCP connection

OpenAI's [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) is an alternative where supported by your workspace. It connects a private MCP service to supported OpenAI products. It does not automatically publish your browser dashboard. Follow the current provider instructions for tunnel creation and authorization.

## No extra server API key is required for MCP

Your ChatGPT service supplies its model. WavePilot authenticates your account and executes authorized tools. The optional **in-dashboard OpenAI advisor** is a separate API integration with separate billing.

The same separation applies to other MCP clients: model access and any billing belong to that client. WavePilot does not collect those providers' model API keys.

## Claude tools

For Claude Code, the documented remote HTTP pattern is:

```sh
claude mcp add --transport http wavepilot https://radio.example.com/mcp
```

Then complete the client's browser authorization flow. For a Claude web custom connector, use the current [Claude connector guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp). Its documented cloud callback is `https://claude.ai/api/mcp/auth_callback`. If the client requests a pre-registered client ID, register that exact callback with the server's `/oauth/register` endpoint using `token_endpoint_auth_method: none`; this server does not issue a client secret for public clients.

See the current [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp). Do not substitute a callback copied from another AI provider.

## Gemini clients

For Gemini CLI, a remote HTTP entry can use its documented configuration shape:

```json
{
  "mcpServers": {
    "wavepilot": {
      "httpUrl": "https://radio.example.com/mcp"
    }
  }
}
```

Use the client's OAuth discovery/authentication flow. Native browser callbacks may use `http://localhost:<port>/oauth/callback`; they remain exactly registered and PKCE-bound. See the current [Gemini CLI MCP guide](https://geminicli.com/docs/tools/mcp-server/).

Gemini Apps developer-mode/custom MCP features are a different product path with their own availability and setup requirements. Consult [Google's developer-mode guidance](https://developers.google.com/connected-apps/mcp/dev-mode/usage). These paths are interoperability targets, not a claim that every listed product/account has been acceptance-tested.

## Useful first requests

1. “Read `radio_status` and `capabilities_get`. Explain the current source and mode.”
2. “Tune 145500000 Hz in NFM with a 12500 Hz filter and start reception.”
3. “Start a 30-second audio recording. When it completes, list recordings and give me its actual download URL.”
4. “Save the current complete setup as ‘Local listening’ in Favorites.”
5. “Use the saved antenna location to list predicted passes in the next three hours. Distinguish predictions from measured signals.”

Do not ask the model to invent a decoder or claim a transmitter is active merely because a frequency is catalogued. Live audio needs the browser's speaker enabled. MCP can tune the shared stream, but it cannot silently override browser autoplay restrictions.

## Account changes and reconnecting

Password changes revoke sessions/grants for that user. Reconnect the client with the new account credentials. A client may cache the tool list; refresh the connection after a server capability change.
