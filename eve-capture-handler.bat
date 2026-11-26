@ECHO OFF
REM capture:// handler for EVE-NG: streams tcpdump from the EVE server into Wireshark.
REM Unlike the stock handler it pins the SSH host key, so plink -batch works and
REM keeps working when the VM's IP changes.
REM
REM Edit the three values below. Get the fingerprint with (on the EVE server):
REM   ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
SETLOCAL
SET "EVE_USER=root"
SET "EVE_PASS=CHANGE_ME"
SET "EVE_HOSTKEY=SHA256:CHANGE_ME"

SET "TARGET=%~1"
SET "TARGET=%TARGET:capture://=%"
FOR /F "tokens=1,2 delims=/ " %%a IN ("%TARGET%") DO (SET "HOST=%%a" & SET "IFACE=%%b")
SET "FILTER="
IF "%IFACE%"=="pnet0" SET "FILTER= not port 22"

"C:\Program Files\EVE-NG\plink.exe" -batch -ssh -hostkey %EVE_HOSTKEY% -pw %EVE_PASS% %EVE_USER%@%HOST% "tcpdump -U -i %IFACE% -s 0 -w -%FILTER%" | "C:\Program Files\Wireshark\Wireshark.exe" -k -i -
