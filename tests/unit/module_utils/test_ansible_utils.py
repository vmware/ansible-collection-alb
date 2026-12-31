
############################################################################
# ========================================================================
# Copyright 2021 VMware, Inc.  All rights reserved. VMware Confidential
# ========================================================================
###

# Copyright 2021 VMware, Inc.  All rights reserved. VMware Confidential
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from copy import deepcopy

import pytest

from ansible_collections.vmware.alb.plugins.module_utils.utils import ansible_utils
from ansible_collections.vmware.alb.plugins.module_utils.utils.ansible_utils import (avi_ansible_api, avi_obj_cmp, ref_n_str_cmp)

try:
    from unittest.mock import MagicMock, patch
except ImportError:
    from mock import MagicMock, patch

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


existing_vs = {
    "url": "https://192.168.15.18/api/virtualservice/virtualservice-1#test-vs",
    "uuid": "virtualservice-1",
    "name": "test-vs",
    "tenant_ref": "https://192.168.15.18/api/tenant/admin#admin",
    "ssl_key_and_certificate_refs": [
        "https://192.168.15.18/api/sslkeyandcertificate/sslkeyandcertificate-1#test-cert"
    ],
    "session_key_forwarder_ref": "https://192.168.15.18/api/sessionkeyforwarder/sessionkeyforwarder-1#test-skf",
}
vs_sensitive_fields = {'session_key_forwarder_ref', 'ssl_key_and_certificate_refs'}


class FakeModule(object):

    def __init__(self, check_mode=False, **params):
        self.check_mode = check_mode
        self.params = dict(
            controller='192.168.15.18', username='admin', password='example', api_version='32.1.4',
            tenant='admin', tenant_uuid='', state='present', **params)
        self.argument_spec = dict((k, {}) for k in self.params)

    def exit_json(self, **kwargs):
        return kwargs


def run_avi_ansible_api(module, existing_obj):
    api = MagicMock()
    api.get_object_by_name.return_value = deepcopy(existing_obj)
    api.put.return_value.status_code = 200
    with patch.object(ansible_utils, 'ApiSession') as api_session:
        api_session.get_session.return_value = api
        result = avi_ansible_api(module, 'virtualservice', vs_sensitive_fields)
    return result, api


@pytest.mark.parametrize('check_mode', [False, True])
@pytest.mark.parametrize('refs', [
    ['/api/sslkeyandcertificate?name=test-cert'],
    ['https://192.168.15.18/api/sslkeyandcertificate/sslkeyandcertificate-1#test-cert'],
    None,
])
def test_same_certificate_refs_are_not_a_change(refs, check_mode):
    """
    An object with a certificate reference which already matches must not be updated,
    also when the reference is not given in the task and only comes from the controller.
    """
    module = FakeModule(check_mode=check_mode, name='test-vs', ssl_key_and_certificate_refs=refs)
    result, api = run_avi_ansible_api(module, existing_vs)
    assert result['changed'] is False
    api.put.assert_not_called()


@pytest.mark.parametrize('check_mode', [False, True])
def test_different_certificate_refs_are_a_change(check_mode):
    module = FakeModule(
        check_mode=check_mode, name='test-vs',
        ssl_key_and_certificate_refs=['/api/sslkeyandcertificate?name=other-cert'])
    result, api = run_avi_ansible_api(module, existing_vs)
    assert result['changed'] is True
    assert api.put.call_count == (0 if check_mode else 1)


def test_new_certificate_refs_are_a_change():
    existing = dict((k, v) for k, v in existing_vs.items() if k not in vs_sensitive_fields)
    module = FakeModule(name='test-vs', ssl_key_and_certificate_refs=['/api/sslkeyandcertificate?name=test-cert'])
    result, api = run_avi_ansible_api(module, existing)
    assert result['changed'] is True
    assert api.put.call_count == 1


def test_secret_fields_are_still_always_a_change():
    secret = {"name": "test-user", "private_key": "example"}
    assert not avi_obj_cmp(deepcopy(secret), deepcopy(secret), sensitive_fields={'private_key'})
