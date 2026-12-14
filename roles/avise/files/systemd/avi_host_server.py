#!/usr/bin/env python

############################################################################
# ========================================================================
# Copyright (c) 2026 Broadcom Inc. and/or its subsidiaries. All Rights Reserved. Broadcom Confidential.
# ========================================================================
###

"""
What is the service functionality?
> To accept a command as string on Unix Domain Socket and respond with out, err and return code.
Only root peers (SO_PEERCRED uid 0) are served, and only the fixed set of host operations
used by the SE container scripts and se_agent (see ALLOWED_COMMANDS and LEGACY_COMMANDS) is run.
Commands are executed without a shell; anything else is rejected with return code 126.

How is the service started?
> The service is started by Cloud Connector before SE container comes up in LSC.

How is the service stopped?
> Stopping avise service automatically stop avihost service in its post stop section

Where does it run?
> The service runs on the host of SE in LSC mode. NOTE: The service is applicable only for container based deployments

What happens when exceptions are hit?
> The service is run with auto-restart by systemd and it is stateless.

What is the location of its log-files on the host.
> Logs are stored at `/var/log/avi_host.log` of the host with logrotation enabled

Are there any service dependencies with respect to SE container?
> It needs python2 / python3 to be installed in the host

If the SE container is stopped, will avihost service get stopped?
> Yes, it is done as a part of poststop section of avise

Can the service run when the container is not running?
> We will stop the service upon SE service termination.
The service running post SE stopped causes no harm, though.

Any upgrade implications? when a SE container is upgraded from x to x+1, will the host service also get upgraded from x to x+1 ?
> The avihost is written and maintained in such a fashion that it is lightweight and can support different versions of AVI SE.
Having said that, we upgrade avihost and related items, whenever SE is getting upgraded.
"""

import socket
import os
import subprocess
import logging
import traceback
import re
import struct
import functools
from logging.handlers import RotatingFileHandler

log_file = "/var/log/avi_host.log"
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
# 20MB file limit for logging
handler = RotatingFileHandler(log_file, maxBytes=20 * 1024 * 1024, backupCount=1)
formatter = logging.Formatter("%(asctime)s - %(message)s")
handler.setFormatter(formatter)
logger.addHandler(handler)

SERVER_ADDRESS = '/root/se_domain_socket'
CURRENT_VERSION = "v1"

# NOTE: This file must stay Python 2.7 and 3.6+ compatible, as it runs on the
# customer's host python (see avihost_service_script.sh).

# Linux value; Python 2 does not export the constant.
SO_PEERCRED = getattr(socket, "SO_PEERCRED", 17)
COMMAND_TIMEOUT = "120"
REJECTED_RC = 126

# Argument validators
IFNAME = r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,14}"
CPUS = r"[0-9]{1,4}(?:-[0-9]{1,4})?(?:,[0-9]{1,4}(?:-[0-9]{1,4})?)*"
PID = r"[1-9][0-9]{0,9}"
CSET = r"(?:dp_set|se_root)"

# Plain commands accepted from the SE container. Each pattern is matched against the
# whitespace-normalised command; validators cannot match a space, so a pattern
# token always corresponds to exactly one argv element.
# Any command an SE script or se_agent sends through avi_host_client.py must be listed
# here (or in LEGACY_COMMANDS); anything else is rejected with rc 126.
ALLOWED_COMMANDS = [re.compile("^" + pattern + r"\Z") for pattern in (
    # docker_stop_se.sh, restore_interfaces.sh, pci_unbind.py
    "ifup " + IFNAME,
    "ifdown " + IFNAME,
    # docker_initialize.sh, docker_stop_se.sh (start/disable: 30.2.x - 31.1.x)
    "systemctl (?:stop|restart|start|disable) NetworkManager",
    # se_agent NTP status
    r"systemctl is-active (?:ntp|ntpd|chronyd)\.service",
    "ntpq -pn",
    "chronyc -n sources",
    # se_agent cpu stats and se_bash_utils.sh cpuset_shield / shield_destroy
    "cset set -l",
    "cset set --cpu=" + CPUS + " --mem=" + CPUS + " --set=" + CSET,
    "cset set --destroy --set=" + CSET,
    "cset proc --move --fromset=root --toset=se_root",
    "cset proc --kthread --fromset=root --toset=se_root --force",
    "cset proc --toset=dp_set --move --pid " + PID + " --threads",
    "taskset -pc " + CPUS + " " + PID,
    "cat /sys/devices/system/node/online",
    # docker_bashrc.sh (HOST_DPDK)
    "modprobe (?:vfio-pci|vhost-net)",
    # docker_initialize.sh, 30.2.x - 31.1.x
    "nft add rule mangle POSTROUTING udp dport 3784 ip ttl set 255",
)]

# Characters allowed in a plain command: no quotes, no shell metacharacters, no
# whitespace other than space.
SAFE_COMMAND = re.compile(r"^[A-Za-z0-9 ._,:/=-]+\Z")

# grep -w word constituents
NOT_WORD_BEFORE = r"(?<![A-Za-z0-9_])"
NOT_WORD_AFTER = r"(?![A-Za-z0-9_])"

NOIOMMU_PATH = "/sys/module/vfio/parameters/enable_unsafe_noiommu_mode"


def get_peer_creds(conn):
    """Return (pid, uid, gid) of the process connected on the unix socket"""
    creds = conn.getsockopt(socket.SOL_SOCKET, SO_PEERCRED, struct.calcsize("3i"))
    return struct.unpack("3i", creds)


def execute_argv(argv):
    """Execute command with timeout of 120 seconds, without a shell"""
    op = subprocess.Popen(["timeout", COMMAND_TIMEOUT] + argv,
                          stderr=subprocess.PIPE, stdout=subprocess.PIPE)
    output, error = op.communicate()
    return op.returncode, output, error


def to_text(data):
    """Decode command output"""
    return data.decode("utf-8", "replace")


def enable_noiommu():
    """Equivalent of: echo 1 > /sys/module/vfio/parameters/enable_unsafe_noiommu_mode"""
    try:
        # python2 open() has no encoding argument
        with open(NOIOMMU_PATH, "w") as param:  # pylint: disable=unspecified-encoding
            param.write("1\n")
    except (IOError, OSError) as ex:
        error = "{}: {}".format(NOIOMMU_PATH, getattr(ex, "strerror", None) or ex)
        return 1, b"", error.encode("utf-8")
    return 0, b"", b""


def ps_pids(match, exclude):
    """
    Equivalent of: ps -ef | grep -w <match> | egrep -v <exclude> | awk '{print $2}'
    The pipeline's exit code is awk's, i.e. 0.
    """
    _, output, error = execute_argv(["ps", "-ef"])
    match_re = re.compile(NOT_WORD_BEFORE + re.escape(match) + NOT_WORD_AFTER)
    exclude_re = re.compile(exclude)
    pids = []
    for line in to_text(output).splitlines():
        if match_re.search(line) and not exclude_re.search(line):
            fields = line.split()
            pids.append(fields[1] if len(fields) > 1 else "")
    return 0, "\n".join(pids).encode("utf-8"), error


def cpu_affinity(pid):
    """Equivalent of: taskset -pc <pid> | awk '{print $NF}'"""
    _, output, error = execute_argv(["taskset", "-pc", pid])
    fields = [(line.split() or [""])[-1] for line in to_text(output).splitlines()]
    return 0, "\n".join(fields).encode("utf-8"), error


# Commands that use shell syntax, sent verbatim by se_bash_utils.sh (cpuset_shield) and
# docker_bashrc.sh of every supported SE version. They are matched exactly and carried
# out in python.
LEGACY_COMMANDS = [
    (re.compile(r"^echo 1 > " + re.escape(NOIOMMU_PATH) + r"\Z"),
     lambda match: enable_noiommu()),
    (re.compile(r"^ps -ef \| grep -w se_dp \| egrep -v 'master process\|gdb\|grep' \| "
                r"awk '\{print \$2\}'\Z"),
     lambda match: ps_pids("se_dp", "master process|gdb|grep")),
    (re.compile(r"^ps -ef \| grep -w 'se_dp: worker process ([0-9]{1,4}):' \| "
                r"egrep -v 'aster process\|gdb\|grep' \| awk '\{print \$2\}'\Z"),
     lambda match: ps_pids("se_dp: worker process {}:".format(match.group(1)),
                           "aster process|gdb|grep")),
    (re.compile(r"^taskset -pc (" + PID + r") \| awk '\{print \$NF\}'\Z"),
     lambda match: cpu_affinity(match.group(1))),
]


def authorize_command(command):
    """
    Return a callable executing the command, which returns (returncode, output, error),
    or None if the command is not permitted.
    """
    for pattern, run_legacy in LEGACY_COMMANDS:
        match = pattern.match(command)
        if match:
            return functools.partial(run_legacy, match)

    if not SAFE_COMMAND.match(command):
        return None

    argv = command.split()
    normalised = " ".join(argv)
    for pattern in ALLOWED_COMMANDS:
        if pattern.match(normalised):
            return functools.partial(execute_argv, argv)
    return None


def send_response(conn, version, returncode, output, error):
    # Send the response back to the client

    output, error = output.strip(), error.strip()

    if version == CURRENT_VERSION:
        conn.sendall("#version:{}#ret:{}#aviout:".format(CURRENT_VERSION, returncode).encode("utf-8"))
        conn.sendall(output)
        conn.sendall("#avierror:".encode("utf-8"))
        conn.sendall(error)
        conn.sendall("#avidone#".encode("utf-8"))
        logger.debug("Sent response for %s", CURRENT_VERSION)
        return

    # Legacy handling of o/p and error differently
    if returncode:
        logger.error("command execution failed %s %s", error, returncode)
        conn.sendall(error)
        conn.sendall("#ret:{}#avierror#".format(returncode).encode("utf-8"))
    else:
        logger.debug("command output %s", output)
        conn.sendall(output)
        conn.sendall("#avidone#".encode("utf-8"))
    logger.debug("Sent response for Legacy version")


def block_and_recv(conn):
    # Receive the data in small chunks and retransmit it
    input_str = ""
    while True:
        data = conn.recv(64)
        input_str = input_str + data.decode("utf-8")
        logger.debug("input_str=%s", input_str)
        if "#avicmddone#" in input_str:
            split_list = re.split("#version:|#cmd:|#avicmddone#", input_str)
            if len(split_list) == 2:
                # Legacy format: "<command>#avicmddone#"
                # split_list = ["<command>", ""]
                return [split_list[1], split_list[0]]
            else:
                # v1 format: "#version:{version_tag}#cmd:{command}#avicmddone#"
                # split_list = ["", "<command>", "<version_tag>", ""]
                return split_list[1:-1]


def create_uds_socket():
    # Make sure the socket does not already exist
    try:
        os.unlink(SERVER_ADDRESS)
    except OSError as error:
        if os.path.exists(SERVER_ADDRESS):
            exception = traceback.format_exc()
            logger.error("Failed to unlink domain stream socket: %s", exception)
            raise Exception("Failed to unlink domain stream socket: {}".format(exception))

    # Create a UDS socket
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.bind(SERVER_ADDRESS)
        # Allow concurrent connections during parallel NIC interface bringup.
        sock.listen(20)
        logger.info("Listening on %s", SERVER_ADDRESS)
        return sock
    except Exception:
        exception = traceback.format_exc()
        logger.error("socket listen failed: %s", exception)
        raise Exception("socket listen failed: {}".format(exception))


def run():
    sock = create_uds_socket()
    while True:
        # Valid Formats:
        # Legacy: (20.1.4 - <21.1.1)
        #    Input  : {command}#avicmddone#
        #    Output :
        #        * If error : {error}#ret:{return_code}#avierror#
        #        * Else     : {output}#avidone#
        #
        # v1: (21.1.1 and above)
        #    Input  : #version:{version_tag}#{command}#avicmddone#
        #    Output : #version:{version_tag}#ret:{return_code}#aviout:{output}#avierror:{error}#avidone#

        # Wait for a connection
        logger.debug('waiting for a connection')
        conn, client_address = sock.accept()
        version = CURRENT_VERSION
        try:
            version, command = block_and_recv(conn)
            version, command = version.strip(), command.strip()

            # Only root may use the service. The peer is not pinned to the SE container's
            # cgroup / PID namespace: the SE container is the expected caller, so pinning it
            # would not restrict what a compromised container can request; the command
            # allowlist below does that.
            pid, uid, gid = get_peer_creds(conn)
            if uid != 0:
                logger.warning("Rejected peer pid=%d uid=%d gid=%d", pid, uid, gid)
                send_response(conn, version, REJECTED_RC, b"", b"avihost: peer not permitted")
                continue

            # Empty command, send error response
            if not command:
                send_response(conn, version, 255, b"", b"Received empty command")
                continue

            # AVI induced crash (A way to restart the service)
            if command == "#avicrash#":
                raise Exception("AVI induced crash")

            execute = authorize_command(command)
            if execute is None:
                logger.warning("Rejected command from pid=%d uid=%d: %r", pid, uid, command)
                send_response(conn, version, REJECTED_RC, b"", b"avihost: command not permitted")
                continue

            logger.debug("received command %s from pid=%d", command, pid)
            returncode, output, error = execute()
            send_response(conn, version, returncode, output, error)

        # If exception is hit, log the exception, send it to the client,
        # raise another exception and let the process crash
        except Exception as ex:
            exception = traceback.format_exc()
            logger.error("Exception hit: %s", exception)
            send_response(conn, version, 255, b"", exception.encode("utf-8"))
            raise Exception("Exception hit: {}".format(exception))

        # Clean up the connection
        finally:
            conn.close()


if __name__ == "__main__":
    run()
