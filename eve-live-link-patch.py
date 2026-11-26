#!/usr/bin/env python3
"""
EVE-NG Community 6.2.x: allow changing/adding links on RUNNING nodes ("live linking").

What it changes (each file is backed up once as <file>.orig-livelink.bak):
  1. /opt/unetlab/html/includes/__lab.php
       - liveWire(): calls the root-side wrapper action after a link/unlink is saved
       - connectNode(): calls liveWire() after a successful link and after an unlink
       - addNetwork(): networks created by the web UI default to visible so they get saved
  2. /opt/unetlab/wrappers/unl_wrapper
       - new root-only action "livelink" (moves the node's TAP between bridges)
  3. /opt/unetlab/html/themes/default/js/actions.js    (legacy UI: show the plug on running nodes)
  4. /opt/unetlab/html/themes/default/js/functions.js  (legacy UI: do not cancel links to running nodes,
                                                        keep the Interfaces dialog editable)

Usage (run as root on the EVE server):
    python3 eve-live-link-patch.py            # apply
    python3 eve-live-link-patch.py --root /tmp/test-root    # apply to a copy of the tree (testing)

Safe to run twice: already-patched files are skipped. PHP files are syntax-checked with
"php -l" and restored from the backup if the check fails. No service restart is needed;
hard-refresh the browser (Ctrl+F5) afterwards.
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = "/"
if "--root" in sys.argv:
    ROOT = sys.argv[sys.argv.index("--root") + 1]


def path(rel):
    return os.path.join(ROOT, rel)


def read(p):
    return open(p, encoding="utf-8", errors="surrogateescape").read()


def write(p, s):
    open(p, "w", encoding="utf-8", errors="surrogateescape").write(s)


def backup(p):
    b = p + ".orig-livelink.bak"
    if not os.path.exists(b):
        shutil.copy(p, b)
    return b


def php_check(p, bak):
    r = subprocess.run(["php", "-l", p], capture_output=True, text=True)
    print("   php -l:", (r.stdout + r.stderr).strip())
    if r.returncode != 0:
        shutil.copy(bak, p)
        sys.exit("PHP syntax error -> original restored, nothing applied for " + p)


# ---------------------------------------------------------------- 1. __lab.php
LAB = path("opt/unetlab/html/includes/__lab.php")
print("1) __lab.php")
s = read(LAB)
if "function liveWire(" in s:
    print("   already patched, skipped")
else:
    bak = backup(LAB)

    # 1a) networks created from the UI default to visible
    anchor = "\tpublic function addNetwork($p) {\n\t\t$p['id'] = $this -> getFreeNetworkId();\n"
    assert s.count(anchor) == 1, "addNetwork anchor not found"
    s = s.replace(anchor, anchor +
        "\n\t\t// Networks created from the web UI do not send visibility; default to visible so they are saved before nodes attach\n"
        "\t\tif (!isset($p['visibility'])) {\n\t\t\t$p['visibility'] = 1;\n\t\t}\n", 1)

    # 1b) connectNode(): call liveWire after link / unlink
    start = s.index("\tpublic function connectNode(")
    end = s.index("\tpublic function ", start + 10)
    seg = s[start:end]

    m = re.search(r"return 20034;\n(\s*)\}\n", seg)
    assert m, "ethernet link block not found"
    seg = seg[:m.end()] + m.group(1) + "$this -> liveWire($n, $interface_id, $interface_link);\n" + seg[m.end():]

    m = re.search(r"if \(\$this -> nodes\[\$n\] -> unlinkInterface\(\$interface_id\) !== 0\) \{.*?return 20035;\n\s*\}\n", seg, re.S)
    assert m, "unlink block not found"
    seg = (seg[:m.end()]
           + "\t\t\t\t// Live: detach the TAP from its bridge now (the node may be running)\n"
           + "\t\t\t\t$this -> liveWire($n, $interface_id, 0);\n" + seg[m.end():])
    s = s[:start] + seg + s[end:]

    # 1c) the liveWire() method itself
    method = (
        "\t/**\n"
        "\t * Wire a running node's interface to a network now (runs the root-side 'livelink' action).\n"
        "\t */\n"
        "\tpublic function liveWire($n, $iface, $net_id) {\n"
        "\t\t$cmd = 'sudo /opt/unetlab/wrappers/unl_wrapper -a livelink -T '.$this -> getTenant().' -F '.escapeshellarg($this -> path.'/'.$this -> filename).' -D '.(int) $n.' -I '.(int) $iface.' -N '.(int) $net_id.' 2>&1';\n"
        "\t\texec($cmd, $o, $rc);\n"
        "\t\tif ($rc !== 0) {\n"
        "\t\t\terror_log(date('M d H:i:s ').'WARNING: live wiring returned '.$rc.': '.implode(' ', $o));\n"
        "\t\t}\n"
        "\t\treturn $rc;\n"
        "\t}\n\n")
    i = s.index("\tpublic function connectNode(")
    s = s[:i] + method + s[i:]
    write(LAB, s)
    php_check(LAB, bak)
    print("   patched")

# ------------------------------------------------------------ 2. unl_wrapper
WRAP = path("opt/unetlab/wrappers/unl_wrapper")
print("2) unl_wrapper")
w = read(WRAP)
if "case 'livelink':" in w:
    print("   already patched, skipped")
else:
    bak = backup(WRAP)
    assert w.count("getopt('oT:D:F:a:')") == 1, "getopt line not found"
    w = w.replace("getopt('oT:D:F:a:')", "getopt('oT:D:F:a:I:N:')", 1)
    old_lists = "Array('delete', 'export', 'start', 'stop', 'wipe')"
    assert w.count(old_lists) == 2, "action lists not found"
    w = w.replace(old_lists, "Array('delete', 'export', 'start', 'stop', 'wipe', 'livelink')")
    case = r"""	case 'livelink':
		// Live (running node) interface change: move the node's TAP to the target network bridge
		if (!isset($node_id) || !isset($options['I']) || !isset($options['N'])) {
			error_log(date('M d H:i:s ').'ERROR: livelink needs -D -I -N');
			exit(15);
		}
		$iface = (int) $options['I'];
		$net_id = (int) $options['N'];
		$tap = 'vunl'.$tenant.'_'.$node_id.'_'.$iface;
		// Only wire taps that exist (node started with this interface); otherwise the change applies at next start
		exec('ip link show '.$tap.' >/dev/null 2>&1', $o, $rc);
		if ($rc !== 0) {
			exit(0);
		}
		// Detach from whatever bridge it is on now
		exec('readlink /sys/class/net/'.$tap.'/master 2>/dev/null', $m, $mrc);
		if ($mrc === 0 && !empty($m[0])) {
			exec('brctl delif '.basename(trim($m[0])).' '.$tap.' 2>/dev/null');
		}
		if ($net_id === 0) {
			// Unlinked
			exit(0);
		}
		if (!isset($lab -> getNetworks()[$net_id])) {
			error_log(date('M d H:i:s ').'ERROR: livelink network not found');
			exit(10);
		}
		$net = $lab -> getNetworks()[$net_id];
		if ($net -> isCloud()) {
			$br = $net -> getNType();
		} else {
			$br = 'vnet'.$tenant.'_'.$net_id;
			if (!isBridge($br) && !isOvs($br)) {
				// Same bridge creation as 'start' does for internal networks
				$p = Array('name' => $br, 'type' => $net -> getNType(), 'count' => $net -> getCount());
				if (addNetwork($p) !== 0) {
					error_log(date('M d H:i:s ').'ERROR: livelink cannot create bridge '.$br);
					exit(11);
				}
			}
		}
		$rc = connectInterface($br, $tap);
		exit($rc === 0 ? 0 : 12);

"""
    anchor = "\tcase 'start':\n"
    assert w.count(anchor) == 1, "start case anchor not found"
    w = w.replace(anchor, case + anchor, 1)
    write(WRAP, w)
    php_check(WRAP, bak)
    print("   patched")

# --------------------------------------------------------- 3/4. legacy UI JS
JS = path("opt/unetlab/html/themes/default/js/")


def js_patch(name, old, new, label):
    p = JS + name
    t = read(p)
    if t.count(old) == 1:
        backup(p)
        write(p, t.replace(old, new, 1))
        print("   %s: patched" % label)
    elif new in t:
        print("   %s: already patched, skipped" % label)
    else:
        sys.exit("%s: expected text not found in %s (different EVE version?)" % (label, name))


print("3) legacy UI actions.js / functions.js")
js_patch("actions.js",
         " && ( $(this).attr('data-status') == 0 || $(this).attr('data-status') == undefined ) && !$('#lab-viewport')",
         " && !$('#lab-viewport')",
         "plug visible on running nodes")
js_patch("functions.js",
         "if ( linksourcedata['status'] == 2 || linktargetdata['status'] == 2 ) { lab_topology.detach( info.connection ) ; return }",
         "/* live linking: running nodes are allowed */",
         "links to running nodes are kept")
js_patch("functions.js",
         """var disabled = values['node_status'] == 2 ? ' disabled="disabled" ' : "";""",
         """var disabled = "";  /* live linking: interfaces stay editable on running nodes */""",
         "interfaces dialog editable")

print("Done. Hard-refresh the browser (Ctrl+F5).")
