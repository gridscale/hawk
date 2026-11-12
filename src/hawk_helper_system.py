import gshawk.vars
import os
import subprocess

# Template helpers
class hawk_system:
    @classmethod
    def systemd_version(this):
        """Major version of the running systemd (255 on noble/24.04, >=257 on
        resolute/26.04). Lets a template pick a setting whose config key changed
        across releases (e.g. CrashReboot= on <=255 vs CrashAction= on >=256)."""
        if os.getenv('HAWK_MOCK_SYSTEMD_VERSION') is not None:
            return int(os.getenv('HAWK_MOCK_SYSTEMD_VERSION'))
        # First line is like: "systemd 255 (255.4-1ubuntu8.x)"
        out = subprocess.check_output(["systemctl", "--version"], text=True)
        return int(out.split(None, 2)[1])

gshawk.vars.template_vars['hawk']['systemd_version'] = hawk_system.systemd_version
