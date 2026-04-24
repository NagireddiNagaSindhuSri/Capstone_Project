#!/usr/bin/env python3
""" Pymodbus Server """

__author__ = "James Garland Diarmuid O'Briain"
__copyright__ = "Copyright 2024, SETU"
__licence__ = "European Union Public Licence v1.2"
__version__ = "3.0"

# Install Python modules pyModbus and twisted
#
# ~$ python3 -m pip install pyModbus twisted pyyaml
# ~$ sudo python3 -m pip install pyModbus twisted pyyaml

import os
import sys
import collections
import collections.abc

for _attr in ('Callable', 'Hashable', 'Iterator', 'Mapping', 'MutableMapping',
              'MutableSequence', 'Sequence', 'Set'):
    if not hasattr(collections, _attr):
        setattr(collections, _attr, getattr(collections.abc, _attr))

import yaml
import socket
import pymodbus
from pymodbus.server import StartTcpServer
from pymodbus import ModbusDeviceIdentification
from pymodbus.datastore import ModbusSequentialDataBlock
from pymodbus.datastore import ModbusDeviceContext, ModbusServerContext

remote_ip = "0.0.0.0"
port = 502
euid = os.geteuid() if hasattr(os, 'geteuid') else 0
addr = dict()
file = "blockdata_init.yaml"

label_dict = {
    "di": "Discrete Input Contacts",
    "co": "Discrete Output Coils",
    "ir": "Analogue Input Register",
    "hr": "Analogue Output Holding Register"
}

block_count = {"di": 4, "co": 4, "ir": 8, "hr": 8}

# // Get the local IP address //
hostname = socket.gethostname()
local_ip = socket.gethostbyname(hostname)


def get_blockdata():
    dict_ = dict()

    if not os.path.exists(file):
        print(f"ERROR: '{file}' not found. Cannot start server.")
        sys.exit(1)

    print(f"De-serialising data from '{file}'")
    try:
        with open(file, mode="r") as fh:
            yaml_in = yaml.safe_load(fh)
            for k, v in yaml_in.items():
                dict_[k] = (1, [0, *v])
    except Exception as e:
        print(f"ERROR: YAML file format error in {file}: {e}")
        sys.exit(1)

    return 0, dict_


def clear_shell():
    """Identify the shell type and clear"""

    cmd = "cls" if os.name in ("nt", "dos") else "clear"
    os.system(cmd)
    return 0


def sudo_switch():
    """Make Server run as sudo"""
    if os.name in ("nt", "dos"):
        print("ERROR: This server requires Administrator privileges on Windows.")
        print("       Right-click your terminal and choose 'Run as Administrator'.")
        sys.exit(1)
    args = ["sudo", sys.executable] + sys.argv + [os.environ]
    # // Switch current running process with the sudo //
    print("Switching to root privileges as euid: 0")
    os.execlpe("sudo", *args)
    return 0


def run_pymodbus_server(err, addr):
    """Run the pyModbus Server"""

    # // Create a datastore and populate it with test data //
    store = ModbusDeviceContext(
        di=ModbusSequentialDataBlock(*addr["di"]),
        co=ModbusSequentialDataBlock(*addr["co"]),
        ir=ModbusSequentialDataBlock(*addr["ir"]),
        hr=ModbusSequentialDataBlock(*addr["hr"]),
    )

    context = ModbusServerContext(devices=store)

    # // Populate the Modbus server information fields //
    # // these return as response to identity queries  //
    identity = ModbusDeviceIdentification()
    identity.VendorName = "SETU Modbus Laboratory"
    identity.ProductCode = "PM"
    identity.VendorUrl = "https://pymodbus.readthedocs.io/"
    identity.ProductName = "Modbus Server"
    identity.ModelName = "Python Modbus"
    identity.MajorMinorRevision = "2.0"

    # // Print the initial State //
    clear_shell()
    print()
    print(
        f"  Vendor Name : {identity.VendorName}\n",
        f" Vendor URL  : {identity.VendorUrl}\n",
        f" Product Name: {identity.ProductName}\n",
        f" Model Name  : {identity.ModelName}\n",
        f" Revision    : {identity.MajorMinorRevision}",
    )
    print()
    print(f"  Initial State\n  {'-' * 13}\n")
    msg = f"  ERROR: There is no '{file}' file, using default blockdata\n"
    if err == 1:
        print(msg)
    buf = len(max(list(label_dict.values()), key=len)) + 2
    for k, v in label_dict.items():
        if k[1] != "r":
            list_ = [str(bool(x)) for x in addr[k][1][1:block_count[k]+1]]
            print(f"  {v:<{buf}}: ", f"{', '.join(list_)}")
        else:
            list_ = [str(x) for x in addr[k][1][1:block_count[k]+1]]
            print(f"  {v:<{buf}}:", f"[ {', '.join(list_)} ]")
    print()

    # // Start the Modbus Server //
    print(f"  Listening on {local_ip}:{port} for {remote_ip}:*")
    print(f"  Initiating Modbus daemon... ")
    StartTcpServer(context=context, identity=identity, address=(remote_ip, port))


if __name__ == "__main__":
    if euid != 0:
        print("Running with Effective User ID (euid):", euid)
        sudo_switch()
    err, dict_ = get_blockdata()
    run_pymodbus_server(err, dict_)

# // End //
sys.exit()
