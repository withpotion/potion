# Potion plugin

Private podcast feeds for Claude. Create a feed, add episodes to it, and subscribe to it in
whatever podcast app you already use.

## What it gives Claude

- **The Potion connector** (`https://api.withpotion.io/mcp/claude`), for creating and managing
  feeds and episodes. It signs in over OAuth, so there is no key to paste.
- **Skills from Potion's server**, which Claude loads where it supports skills from an MCP
  server, and which update with the server rather than with this plugin. One covers the feed
  workflow: that an RSS URL is the thing to hand you, how scheduling works, and when a feed is
  worth suggesting. One covers uploading audio from your own machine, which a tool call cannot
  do because it has no way to carry the bytes. One covers setup: connecting, signing in, and the
  part everyone gets stuck on, adding the feed in your podcast app.

## Installing it

```
/plugin marketplace add withpotion/potion
/plugin install potion@potion
```

Then `/mcp` to authorize the connector. Potion emails you a 6-digit code, and typing it into the
sign-in page creates your account if you do not have one yet.

## What it does not do

This connector does not generate audio. Potion's own API can narrate text into speech, and that is
not part of this plugin. Bring audio you already have, or produce it with the text-to-speech you
already use, and Potion delivers it.

Large file uploads and API key regeneration are HTTP-only for the same reason: a tool call cannot
carry raw audio, and a connector has nowhere to put a replacement key.

## Links

- [API documentation](https://api.withpotion.io/docs)
- [Terms of Service](../../TOS.md) and [Privacy Policy](../../PRIVACY.md)
- [Issues](https://github.com/withpotion/potion/issues)
