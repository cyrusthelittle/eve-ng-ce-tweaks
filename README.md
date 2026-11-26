# eve-ng-ce-tweaks

Small quality-of-life patches and tools for [**EVE-NG Community Edition**](https://www.eve-ng.net/) (EVE-NG CE) network emulation labs — live interface relinking, hiding unused node templates, and a Wireshark capture handler for Windows. Useful for CCNA/CCNP study labs, homelabs, and other network simulation setups built on EVE-NG.

Three small tweaks for **EVE-NG Community Edition 6.2.x**. Unofficial; not affiliated with or endorsed by EVE-NG. Provided as-is, no warranty. Tested on EVE-NG CE 6.2.0-4 only.

**You are responsible for following the EVE-NG EULA and the licences of any images you use.** These tools contain no images and no licence bypass. The live-link patch modifies EVE's files, so check that this is allowed for your use. Back up first (the patcher also makes `.orig-livelink.bak` copies).

## 1. `eve-live-link-patch.py` - change links on running nodes
Lets you connect, disconnect and re-plug interfaces (including to clouds) while a node is running, and fixes the missing plug icon and the link turning red.

```bash
# on the EVE server, as root
python3 eve-live-link-patch.py
```
Idempotent; PHP is syntax-checked and restored on failure. `--root DIR` applies it to a copy of the tree for testing. Hard-refresh the browser (Ctrl+F5) afterwards. Only the legacy UI is patched. Interfaces take effect live only if the node was started with that interface; QEMU nodes are untested. EVE updates may overwrite the patch; just run it again.

## 2. `hide-unused-templates.sh` - hide node types with no image
```bash
./hide-unused-templates.sh            # dry run
./hide-unused-templates.sh --apply    # hide greyed-out templates (moved, not deleted)
./hide-unused-templates.sh --restore  # bring them back
```

## 3. `eve-capture-handler.bat` - right-click Capture -> Wireshark on Windows
Replacement for the stock `capture://` handler, which fails under `plink -batch` because the SSH host key isn't cached. Needs the EVE-NG Windows client pack (for `plink.exe`) and Wireshark. Edit the credentials/host key at the top, then register it for your user (no admin needed):

```powershell
reg add 'HKCU\Software\Classes\capture' /ve /d 'URL:EVE capture' /f
reg add 'HKCU\Software\Classes\capture' /v 'URL Protocol' /d '' /f
reg add 'HKCU\Software\Classes\capture\shell\open\command' /ve /d 'C:\path\to\eve-capture-handler.bat %1' /f
```
Open the EVE web UI by IP address. In the UI: start the node, right-click it, Capture, pick the interface. Don't commit your real password or host key to a public repo.
