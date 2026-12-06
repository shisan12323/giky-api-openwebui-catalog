# Giky API Catalog Review for Open WebUI

Add two read-only Workspace Tools to a self-hosted Open WebUI instance. List [Giky API](https://gikyapi.com/) image and video model slugs and compare one to four models' published rate cards for a chosen operation and resolution before preparing a media batch.

## Import

Review `giky_catalog.py` at the selected release. In Open WebUI, use **Workspace → Tools** to create or import a Tool from that file. This requires the appropriate instance permissions. The model used for a later chat must support tool calls.

By default the Tool makes an unauthenticated HTTPS GET to the fixed public catalog URL. An operator can instead set the Tool's `catalog_snapshot` valve to a saved public JSON file readable from the Open WebUI host. No credentials or generation calls are made by the Tool.

Use `list_giky_models(kind="video")` to obtain slugs and pass the selected ones to `compare_giky_rates` with an operation such as `image-to-video`. An exact synthetic match might return amount `"0.123456"`, unit `second`, and a condition such as `{"audio":false}`. No matching rows returns an empty list for that model. Review separately any input-image fees, durations, and multiply by actual usage before estimating a total.

The verification runs Open WebUI's native Tool loader against a synthetic catalog without opening a chat or connecting a provider.
