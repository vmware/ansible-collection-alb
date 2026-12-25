
############################################################################
# ========================================================================
# Copyright 2021 VMware, Inc.  All rights reserved. VMware Confidential
# ========================================================================
###

# Copyright 2021 VMware, Inc.  All rights reserved. VMware Confidential
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import copy

import pytest

from ansible_collections.vmware.alb.plugins.module_utils.utils.ansible_utils import (avi_obj_cmp, ref_n_str_cmp,
                                                                                     merge_with_existing,
                                                                                     cleanup_absent_fields)

new_obj = {
    "name": "testpool1",
    "description": "testpool1",
    "servers": [
        {
            "ip": {
                "addr": "192.168.2.20",
                "type": "V4"
            }
        }
    ]
}


existing_object = {
    "name": "testpool1",
    "description": "testpool1",
    "servers": [
        {
            "ip": {
                "addr": "192.168.2.20",
                "type": "V4"
            }
        }
    ]
}


def test_compare_single_value():
    """
    If both objects are equal then it return true
    If both objects are not equal then it return false
    True if x is subset of y else False
    """
    health_monitor = "https://192.168.11.18:/api/healthmonitor?name=System-HTTPS"
    existing_health_monitor = "https://192.168.11.18:/api/healthmonitor?name=System-HTTP"
    exist = not ref_n_str_cmp(health_monitor, existing_health_monitor)
    assert exist


def test_compare_object():
    """
    If both objects are equal then it return true
    If both objects are not equal then it return false
    """
    exist = avi_obj_cmp(new_obj, existing_object)
    assert exist


# Tests for merge_with_existing, which builds the object a PUT sends.

CERT_1 = "https://10.10.1.1/api/sslkeyandcertificate/sslkeyandcertificate-1111#System-Default-Portal-Cert"
CERT_2 = "https://10.10.1.1/api/sslkeyandcertificate/sslkeyandcertificate-2222#portal-cert-2"


def mapping_rule(index, **extra):
    rule = {
        "index": index,
        "group_match": {"criteria": "AUTH_MATCH_CONTAINS", "groups": ["admins", "ops"]},
        "attribute_match": {"name": "memberOf", "values": ["cn=a", "cn=b"]},
        "assign_role": "ASSIGN_FROM_SELECT_LIST",
    }
    rule.update(extra)
    return rule


# A systemconfiguration object as the controller returns it.
SYSCONF = {
    "uuid": "default",
    "url": "https://10.10.1.1/api/systemconfiguration",
    "_last_modified": "1731900000000000",
    "default_license_tier": "ENTERPRISE",
    "enable_cors": False,
    "ssh_ciphers": ["aes256-ctr", "aes128-ctr"],
    "dns_configuration": {
        "server_list": [{"addr": "10.10.10.10", "type": "V4"}, {"addr": "10.10.10.11", "type": "V4"}],
        "search_domain": "example.com",
    },
    "portal_configuration": {
        "enable_https": True,
        "sslkeyandcertificate_refs": [CERT_1, CERT_2],
        "sslprofile_ref": "https://10.10.1.1/api/sslprofile/sslprofile-1#System-Standard-Portal",
        "allow_basic_authentication": False,
        "http_port": 80,
        "https_port": 443,
        "api_force_timeout": 24,
    },
    "global_tenant_config": {
        "tenant_vrf": False,
        "license_quota": {"reservation": 0, "limit": 100},
    },
    "email_configuration": {
        "from_name": "Avi",
        "mail_server_port": 587,
        "tls_config": {"tls_mode": "TLS_MODE_TLS", "skip_hostname_verification": False},
    },
    "admin_auth_configuration": {
        "allow_local_user_login": True,
        "mapping_rules": [mapping_rule(1)],
        "alternate_auth_configurations": [
            {"index": 1, "auth_profile_ref": "https://10.10.1.1/api/authprofile/authprofile-2#ldap-alt",
             "mapping_rules": [mapping_rule(1), mapping_rule(2)]},
        ],
    },
    "proxy_configuration": {"host": "proxy.example.com", "port": 3128},
}


def sysconf():
    return copy.deepcopy(SYSCONF)


def nest(path, value):
    """nest(('a', 'b'), 1) -> {'a': {'b': 1}}"""
    for step in reversed(path):
        value = {step: value}
    return value


def with_changes(base, *edits):
    """Copy of base with each (path, value) set."""
    out = copy.deepcopy(base)
    for path, value in edits:
        node = out
        for step in path[:-1]:
            node = node[step]
        node[path[-1]] = value
    return out


def without(base, *paths):
    """Copy of base with each path removed."""
    out = copy.deepcopy(base)
    for path in paths:
        node = out
        for step in path[:-1]:
            node = node[step]
        del node[path[-1]]
    return out


def path_ids(value):
    return "/".join(value) if isinstance(value, tuple) else None


def test_put_keeps_the_sub_fields_the_playbook_leaves_out():
    result = merge_with_existing({"portal_configuration": {"api_force_timeout": 12}}, sysconf())
    assert result == with_changes(SYSCONF, (("portal_configuration", "api_force_timeout"), 12))


SCALAR_CHANGES = [
    (("enable_cors",), True),
    (("portal_configuration", "http_port"), 8080),
    (("portal_configuration", "enable_https"), False),
    (("portal_configuration", "api_force_timeout"), 0),
    (("portal_configuration", "sslprofile_ref"), ""),
    (("email_configuration", "tls_config", "tls_mode"), "TLS_MODE_MTLS"),
    (("global_tenant_config", "license_quota", "limit"), 50),
]


@pytest.mark.parametrize("path,value", SCALAR_CHANGES, ids=path_ids)
def test_put_playbook_value_replaces_only_that_value(path, value):
    result = merge_with_existing(nest(path, value), sysconf())
    assert result == with_changes(SYSCONF, (path, value))
    assert not avi_obj_cmp(copy.deepcopy(result), sysconf())


@pytest.mark.parametrize("path", [
    ("default_license_tier",),
    ("portal_configuration",),
    ("portal_configuration", "http_port"),
    ("portal_configuration", "sslkeyandcertificate_refs"),
    ("global_tenant_config", "license_quota", "limit"),
], ids="/".join)
def test_put_none_keeps_the_controller_value(path):
    assert merge_with_existing(nest(path, None), sysconf()) == SYSCONF


def test_put_none_next_to_a_value_and_none_for_a_field_the_controller_does_not_have():
    new = {"portal_configuration": {"http_port": None, "https_port": 8443, "not_a_field": None}}
    assert merge_with_existing(new, sysconf()) == with_changes(SYSCONF, (("portal_configuration", "https_port"), 8443))


def test_put_empty_dicts_keep_every_controller_value():
    assert merge_with_existing({}, sysconf()) == SYSCONF
    assert merge_with_existing({"portal_configuration": {}, "email_configuration": {"tls_config": {}}}, sysconf()) == SYSCONF


@pytest.mark.parametrize("path,value", [
    (("ssh_ciphers",), []),
    (("ssh_ciphers",), ["b", "a", "b"]),
    (("portal_configuration", "sslkeyandcertificate_refs"), [CERT_2]),
    (("dns_configuration", "server_list"), [{"addr": "10.10.10.20"}]),
    (("admin_auth_configuration", "alternate_auth_configurations"),
     [{"index": 1, "mapping_rules": [{"index": 1, "attribute_match": {"values": ["only"]}}]}]),
], ids=["empty-list", "order-and-duplicates", "list-of-refs", "list-of-dicts", "list-inside-a-list"])
def test_put_lists_are_replaced_as_a_whole(path, value):
    assert merge_with_existing(nest(path, copy.deepcopy(value)), sysconf()) == with_changes(SYSCONF, (path, value))


TYPE_CHANGES = [
    # controller value, playbook value, result
    ({"c": 1}, {"d": 2}, {"c": 1, "d": 2}),
    ({"c": 1}, None, {"c": 1}),
    ({"c": 1}, "text", "text"),
    ({"c": 1}, [1], [1]),
    ([1, 2], {"d": 2}, {"d": 2}),
    ("text", {"d": 2}, {"d": 2}),
    (None, {"d": 2}, {"d": 2}),
    ({"c": {"d": 1}}, {"c": {"e": 2}}, {"c": {"d": 1, "e": 2}}),
    ({"c": [1]}, {"c": {"e": 2}}, {"c": {"e": 2}}),
]


@pytest.mark.parametrize("controller_value,playbook_value,expected", TYPE_CHANGES,
                         ids=[str(i) for i in range(len(TYPE_CHANGES))])
def test_put_value_type_changes(controller_value, playbook_value, expected):
    result = merge_with_existing({"a": copy.deepcopy(playbook_value)}, {"a": copy.deepcopy(controller_value), "z": 1})
    assert result == {"a": expected, "z": 1}


def test_put_sub_object_missing_on_the_controller_is_copied_as_sent():
    existing = without(SYSCONF, ("proxy_configuration",))
    sent = {"host": "p.example.com", "port": None}
    result = merge_with_existing({"proxy_configuration": copy.deepcopy(sent)}, existing)
    assert result == with_changes(existing, (("proxy_configuration",), sent))


def deep(depth, leaf):
    """Dicts nested depth levels; every level has a value and a list next to the child."""
    node = leaf
    for level in range(depth, 0, -1):
        node = {"sibling%d" % level: level, "list%d" % level: [level], "child": node}
    return node


@pytest.mark.parametrize("depth", [2, 6])
def test_put_dicts_nested_n_levels_only_the_leaf_changes(depth):
    new = nest(("child",) * depth, {"leaf": "new", "other": None})
    assert merge_with_existing(new, deep(depth, {"leaf": "old", "other": 1})) == deep(depth, {"leaf": "new", "other": 1})


@pytest.mark.parametrize("new,removed", [
    ({"proxy_configuration": {"state": "absent"}}, ("proxy_configuration",)),
    ({"email_configuration": {"tls_config": {"state": "absent"}}}, ("email_configuration", "tls_config")),
    ({"global_tenant_config": {"license_quota": {"state": "absent"}}}, ("global_tenant_config", "license_quota")),
    ({"portal_configuration": {"state": "absent", "http_port": 8080}}, ("portal_configuration",)),
    ({"default_license_tier": {"state": "absent"}}, ("default_license_tier",)),
    ({"email_configuration": {"from_name": "{'state': 'absent'}"}}, ("email_configuration", "from_name")),
], ids=["level-1", "level-2", "level-3", "absent-wins-over-siblings", "on-a-string-field", "written-as-a-string"])
def test_put_state_absent_removes_only_that_field(new, removed):
    assert cleanup_absent_fields(merge_with_existing(new, sysconf())) == without(SYSCONF, removed)


def test_put_state_absent_inside_list_items():
    sent = [mapping_rule(1, attribute_match={"state": "absent"}), {"attribute_match": {"state": "absent"}}, {"index": 3}]
    result = cleanup_absent_fields(merge_with_existing({"admin_auth_configuration": {"mapping_rules": sent}}, sysconf()))
    assert result["admin_auth_configuration"]["mapping_rules"] == [without(mapping_rule(1), ("attribute_match",)),
                                                                   {"index": 3}]
    sent = [{"attribute_match": {"state": "absent"}}]
    result = cleanup_absent_fields(merge_with_existing({"admin_auth_configuration": {"mapping_rules": sent}}, sysconf()))
    assert "mapping_rules" not in result["admin_auth_configuration"]


def test_put_playbook_that_matches_the_controller_or_runs_twice_is_not_a_change():
    same = {"portal_configuration": {"http_port": 80}, "email_configuration": {"tls_config": {"tls_mode": "TLS_MODE_TLS"}},
            "ssh_ciphers": ["aes256-ctr", "aes128-ctr"]}
    assert avi_obj_cmp(merge_with_existing(same, sysconf()), sysconf())
    new = {"portal_configuration": {"api_force_timeout": 12},
           "dns_configuration": {"server_list": [{"addr": "10.10.10.20", "type": "V4"}]}}
    first = merge_with_existing(new, sysconf())
    second = merge_with_existing(copy.deepcopy(new), first)
    assert second == first
    assert avi_obj_cmp(copy.deepcopy(second), copy.deepcopy(first))


def test_put_inputs_are_not_changed_and_the_result_shares_nothing_with_them():
    new = {"portal_configuration": {"http_port": 8080, "sslkeyandcertificate_refs": [CERT_1]},
           "dns_configuration": {"server_list": [{"addr": "10.10.10.20"}]}}
    existing, sent = sysconf(), copy.deepcopy(new)
    result = merge_with_existing(sent, existing)
    result["ssh_ciphers"].append("x")
    result["admin_auth_configuration"]["mapping_rules"][0]["group_match"]["groups"].append("x")
    result["portal_configuration"]["sslkeyandcertificate_refs"].append("x")
    result["dns_configuration"]["server_list"][0]["addr"] = "x"
    assert existing == SYSCONF
    assert sent == new
