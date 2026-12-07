#!/usr/bin/env python3
"""Resolve the Hermes home directory. No hardcoded usernames or drive letters."""
import os

def get_home():
    return (
        os.environ.get("HERMES_HOME")
        or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "hermes")
    )

HOME = get_home()
