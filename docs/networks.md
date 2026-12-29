# Ad network limits used by the packager

Checked in December 2026. Networks change these, so check again before a real launch.

| Network | Package | Size limit | How the store opens |
|---|---|---|---|
| AppLovin | one HTML file | 5 MB | `mraid.open()` |
| Unity Ads | one HTML file | 5 MB | `mraid.open()`, only from a tap after the player has interacted |
| Meta | one HTML file | 2 MB | `FbPlayableAd.onCTAClick()` |
| Google Ads | ZIP | 5 MB | `ExitApi.exit()` |

Also applied to every build: no network requests, silent until the first touch, portrait and landscape, start only
when visible, pause when hidden.

Sources: [Unity playable specifications](https://docs.unity.com/en-us/grow/acquire/creatives/playable/specifications),
[comparison across networks](https://segwise.ai/blog/playable-ad-specs-by-network).

The builds are tested against stand-ins for each container. They have not been uploaded to a real network.
