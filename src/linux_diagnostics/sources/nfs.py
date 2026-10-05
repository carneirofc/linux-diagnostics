"""NFS/CIFS client and server state: mounts, RPC stats, hangs."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal, journal_grep

CATEGORY = Category(
    "nfs",
    "NFS/CIFS mounts, per-mount RPC statistics (retransmissions, timeouts), rpcbind/lockd, exports, automount.",
    [
        files("fstab", "Static mount table", ["/etc/fstab"]),
        cmd(
            "findmnt-network",
            "Mounted network filesystems with options",
            ["findmnt", "-t", "nfs,nfs4,cifs,smb3,fuse.sshfs,9p", "-o", "TARGET,SOURCE,FSTYPE,OPTIONS"],
        ),
        cmd(
            "mount-nfs", "NFS mounts as seen by mount(8)", ["sh", "-c", "mount | grep -E ' type (nfs|nfs4|cifs|smb3)'"]
        ),
        cmd(
            "nfsstat-mounts",
            "nfsstat -m: per-mount negotiated options",
            ["nfsstat", "-m"],
            optional=True,
            ok_codes=(0, 2),
        ),
        cmd(
            "nfsstat-client",
            "NFS client RPC counters (retrans/authrefrsh)",
            ["nfsstat", "-c"],
            optional=True,
            ok_codes=(0, 2),
        ),
        cmd("nfsstat-server", "NFS server counters", ["nfsstat", "-s"], optional=True, ok_codes=(0, 2)),
        files(
            "mountstats",
            "/proc/self/mountstats: per-NFS-mount RPC op latencies, retransmits, xprt state",
            ["/proc/self/mountstats"],
        ),
        cmd("mountstats-tool", "mountstats summary per mount", ["mountstats", "--nfs"], optional=True, ok_codes=(0, 1)),
        files(
            "nfsfs",
            "Kernel NFS client servers and volumes",
            ["/proc/fs/nfsfs/servers", "/proc/fs/nfsfs/volumes"],
            optional=True,
        ),
        cmd("rpcinfo", "Registered RPC programs (rpcbind)", ["rpcinfo", "-p"], optional=True),
        cmd(
            "showmount",
            "Local exports as advertised",
            ["showmount", "-e", "localhost"],
            optional=True,
            timeout=15,
            ok_codes=(0, 1),
        ),
        files("exports", "NFS server exports", ["/etc/exports", "/etc/exports.d/*.exports"], optional=True),
        cmd("exportfs", "Active exports", ["exportfs", "-v"], privileged=True, optional=True),
        files(
            "nfs-conf",
            "NFS client/server configuration",
            ["/etc/nfs.conf", "/etc/nfs.conf.d/*.conf", "/etc/nfsmount.conf", "/etc/idmapd.conf"],
            optional=True,
        ),
        cmd(
            "nfs-services",
            "State of NFS related units",
            [
                "systemctl",
                "--no-pager",
                "-l",
                "status",
                "nfs-client.target",
                "rpcbind.service",
                "rpcbind.socket",
                "nfs-server.service",
                "nfs-idmapd.service",
                "rpc-statd.service",
                "rpc-gssd.service",
                "nfs-utils.service",
                "autofs.service",
            ],
            ok_codes=(0, 3, 4),
        ),
        cmd(
            "nfs-units",
            "mount/automount units and their state",
            ["systemctl", "--no-pager", "list-units", "--all", "--type=mount,automount"],
        ),
        journal(
            "journal-nfs-units",
            "Journal of NFS/rpc units",
            "-u",
            "nfs-client.target",
            "-u",
            "rpcbind.service",
            "-u",
            "rpc-statd.service",
            "-u",
            "nfs-server.service",
            "-u",
            "nfs-idmapd.service",
            "-u",
            "autofs.service",
            "-u",
            "rpc-gssd.service",
        ),
        journal_grep(
            "journal-nfs-kernel",
            "Kernel NFS/RPC/lockd messages (server not responding, stale handles, timeouts)",
            r"\bnfs|sunrpc|rpc[:_ ]|lockd|nlm|stale file handle|not responding|still trying|server .* ok\b|xprt",
            kernel=True,
        ),
        journal_grep(
            "journal-mounts",
            "systemd mount/automount activity and failures",
            r"mount(ed|ing)?[: ]|automount|\.mount|\.automount|unmount",
        ),
        journal_grep("journal-cifs", "CIFS/SMB kernel messages", r"cifs|smb3|smb2|cifs_vfs", kernel=True),
        cmd(
            "nfs-modules",
            "Loaded NFS/RPC kernel modules",
            [
                "sh",
                "-c",
                "lsmod | grep -E '^(nfs|nfsv[34]|nfsd|sunrpc|lockd|rpcsec_gss|grace|cifs|fscache|netfs|auth_rpcgss)'",
            ],
        ),
        cmd(
            "rpc-debug",
            "Kernel RPC/NFS debug masks and timeouts",
            [
                "sh",
                "-c",
                'for f in /proc/sys/sunrpc/*debug /proc/sys/sunrpc/tcp_* /proc/sys/sunrpc/udp_*; do echo "$f = $(cat $f 2>/dev/null)"; done',
            ],
            optional=True,
        ),
        cmd(
            "nfs-processes-blocked",
            "Processes stuck in NFS/RPC wait channels",
            ["sh", "-c", "ps axo pid,stat,wchan:40,etime,comm | awk 'NR==1 || /nfs|rpc|lock|fuse/'"],
        ),
        cmd(
            "autofs-maps",
            "autofs master map",
            ["sh", "-c", "cat /etc/auto.master /etc/auto.master.d/* 2>/dev/null; ls -la /etc/auto.* 2>/dev/null"],
            optional=True,
        ),
        cmd(
            "nfs-ports",
            "Listening/established NFS, rpc and SMB sockets",
            ["sh", "-c", "ss -tunap | grep -E ':(111|2049|20048|32765|32766|32767|445|139)\\b'"],
        ),
    ],
)
