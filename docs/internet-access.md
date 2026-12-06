# Internet access without a custom router arrangement

Local use works on its own. Remote browser and ChatGPT access are optional.

## Recommended public route: an outbound HTTPS tunnel

A named Cloudflare Tunnel is one documented option. It establishes outbound connectivity from your host, so this route does not need inbound router port forwarding or a fixed household public IP. You need your own Cloudflare account and a suitable hostname/domain. Consult the provider for current requirements and charges.

1. Start WavePilot in normal mode and create your account locally.
2. Create a remotely managed tunnel in your Cloudflare dashboard.
3. Add a published application hostname you control, such as `radio.example.com`.
4. With the Compose tunnel service, set its origin service URL to `http://wavepilot:8000`.
5. Put the tunnel token in your private `.env`. Set `ORIGIN=https://radio.example.com` to match the public hostname exactly.
6. Start the optional profile:

```sh
docker compose --profile internet up -d --build
```

For bundled USB reception, enable both profiles: `docker compose --profile usb --profile internet up -d --build` with `MODE=live`.

Open the public URL and sign in. WebSocket proxying must work for live spectrum/audio. Add `/mcp` for the ChatGPT endpoint.

See the [current Cloudflare guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/). The token is a credential: never commit it. The repository does not configure your DNS or create a tunnel for you.

## Keep the OAuth origin consistent

The public origin is used in OAuth discovery and signed download links. An external browser, MCP metadata and `ORIGIN` must agree. Do not use a temporary changing URL for an enduring connection. Restart your own instance after changing environment configuration.

An additional interactive access portal in front of `/mcp` can prevent an AI client from reaching discovery or OAuth. Use WavePilot's supported authentication path and design any extra gateway rules with your MCP client in mind.

## Private MCP alternative

Where available, a supported [OpenAI Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) can connect a private MCP service without making the dashboard public. This is distinct from the browser-access tunnel above.

## Other hosting setups

A conventional HTTPS reverse proxy can also work. It must preserve the host/origin, forward WebSockets, handle application timeouts and supply a valid certificate. This project does not require a particular brand of router, a second router, the author's DNS or an author-operated server.
