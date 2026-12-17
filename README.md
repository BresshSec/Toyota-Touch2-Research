# Toyota Touch 2 Research

Read-only PNG previews from one XE3953 firmware sample. Supply your own local KWI file. The script checks its SHA-256 before processing.

## Kali Linux

Run these commands from the directory containing the firmware.

```bash
sudo apt install python3-pil
git clone https://github.com/BresshSec/Toyota-Touch2-Research.git
cd Toyota-Touch2-Research
python3 preview.py ../13TXDAEU-CA82_9999.kwi
xdg-open preview/overview.png
```

The script stops at the first CRC mismatch in each PNG and renders complete rows from the preceding valid chunks. Eight signatures yield five partial previews and three distinct crops. The first 88 rows of 03 and 07 match, as do the first 180 rows of 04 and 08. Matching crops do not establish that the full images match.

Keep the firmware, vendor manuals and generated images local. The script does not check vehicle compatibility or install updates.
