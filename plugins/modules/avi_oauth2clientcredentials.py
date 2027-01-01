#!/usr/bin/python
# module_check: supported

# Copyright (c) 2026 Broadcom Inc. and/or its subsidiaries. All Rights Reserved. Broadcom Confidential.
# SPDX-License-Identifier: Apache License 2.0

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

ANSIBLE_METADATA = {'metadata_version': '1.1',
                    'status': ['preview'],
                    'supported_by': 'community'}

DOCUMENTATION = '''
---
module: avi_oauth2clientcredentials
author: Parikshit Manur (@pm020058) <parikshit.manur@broadcom.com>
short_description: Module for setup of OAuth2ClientCredentials Avi RESTful Object
description:
    - This module is used to configure OAuth2ClientCredentials object.
    - More examples at U(https://github.com/avinetworks/devops)
options:
    state:
        description:
            - The state that should be applied on the entity.
        default: present
        choices: ["absent", "present"]
        type: str
    avi_api_update_method:
        description:
            - Default method for object update is HTTP PUT.
            - Setting to patch will override that behavior to use HTTP PATCH.
        default: put
        choices: ["put", "patch"]
        type: str
    avi_api_patch_op:
        description:
            - Patch operation to use when using avi_api_update_method as patch.
        choices: ["add", "replace", "delete", "remove"]
        type: str
    avi_patch_path:
        description:
            - Patch path to use when using avi_api_update_method as patch.
        type: str
    avi_patch_value:
        description:
            - Patch value to use when using avi_api_update_method as patch.
        type: str
    audience:
        description:
            - Audience of the access token.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    auth_method:
        description:
            - How the client secret is sent to the token endpoint.
            - Private key jwt is not supported.
            - Enum options - OIDC_CLIENT_AUTH_SECRET_BASIC, OIDC_CLIENT_AUTH_SECRET_POST, OIDC_CLIENT_AUTH_PRIVATE_KEY_JWT.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    auth_server_layer:
        description:
            - Layer of the authorization server, as returned at registration.
            - Set only for vcf registered clients.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    client_id:
        description:
            - Client id at the authorization server.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        required: true
        type: str
    client_name:
        description:
            - Client name in the registration token of a registered client.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    client_secret:
        description:
            - Client secret.
            - Optional with mutual tls.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    configpb_attributes:
        description:
            - Protobuf versioning for config pbs.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: dict
    description:
        description:
            - Description of the oauth2clientcredentials.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    enable_secret_rotation:
        description:
            - Rotate client secret per the rotation policy.
            - Field introduced in 32.2.1.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: bool
    enabled_components:
        description:
            - Components enabled for oauth 2.0 access with this client.
            - Field introduced in 32.1.6.
            - Maximum of 64 items allowed.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: list
        elements: dict
    issuer_url:
        description:
            - Issuer url of the authorization server of a registered client.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    name:
        description:
            - Name of the oauth2clientcredentials.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        required: true
        type: str
    registered_at:
        description:
            - Time a registered client was registered, in seconds since epoch.
            - Field introduced in 32.1.6.
            - Unit is sec.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: int
    scopes:
        description:
            - Scopes requested for the access token.
            - Field introduced in 32.1.6.
            - Maximum of 16 items allowed.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: list
        elements: str
    secret_rotated_at:
        description:
            - Time the secret of a registered client was last set, rotated or reset, in seconds since epoch.
            - Field introduced in 32.1.6.
            - Unit is sec.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: int
    tenant_ref:
        description:
            - Tenant of the oauth2clientcredentials.
            - It is a reference to an object of type tenant.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
    tls_config:
        description:
            - Tls settings for the token endpoint, including the mutual tls client certificate.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: dict
    token_endpoint:
        description:
            - Https url of the oauth 2.0 token endpoint.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        required: true
        type: str
    type:
        description:
            - Type of the client.
            - Cannot be changed.
            - Enum options - OAUTH2_CLIENT_CREDENTIALS_TYPE_EAAS, OAUTH2_CLIENT_CREDENTIALS_TYPE_VCF_REGISTERED.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        required: true
        type: str
    url:
        description:
            - Avi controller URL of the object.
        type: str
    uuid:
        description:
            - Uuid of the oauth2clientcredentials.
            - Field introduced in 32.1.6.
            - Allowed with any value in enterprise, essentials, basic, enterprise with cloud services edition.
        type: str
extends_documentation_fragment:
    - vmware.alb.avi
'''

EXAMPLES = """
- name: Deploy Avi Controller
  hosts: all
  vars:
    avi_credentials:
      username: "admin"
      password: "something"
      controller: "192.168.15.18"
      api_version: "21.1.1"
  tasks:
    - name: Example to create OAuth2ClientCredentials object
      vmware.alb.avi_oauth2clientcredentials:
        avi_credentials: "{{ avi_credentials }}"
        state: present
        name: sample_oauth2clientcredentials
"""

RETURN = '''
obj:
    description: OAuth2ClientCredentials (api/oauth2clientcredentials) object
    returned: success, changed
    type: dict
'''

from ansible.module_utils.basic import AnsibleModule
try:
    from ansible_collections.vmware.alb.plugins.module_utils.utils.ansible_utils import (
        avi_common_argument_spec, avi_ansible_api)
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


def main():
    argument_specs = dict(
        state=dict(default='present',
                   choices=['absent', 'present']),
        avi_api_update_method=dict(default='put',
                                   choices=['put', 'patch']),
        avi_api_patch_op=dict(choices=['add', 'replace', 'delete', 'remove']),
        avi_patch_path=dict(type='str',),
        avi_patch_value=dict(type='str',),
        api_context=dict(type='dict',),
        username=dict(type='str', default=''),
        tenant_uuid=dict(type='str', default=''),
        tenant=dict(type='str', default='admin'),
        password=dict(type='str', default='', no_log=True),
        controller=dict(type='str', default=''),
        api_version=dict(type='str', default='30.2.1'),
        avi_credentials=dict(type='dict',),
        avi_deactivate_session_cache_as_fact=dict(type='bool', default=False),
        audience=dict(type='str',),
        auth_method=dict(type='str',),
        auth_server_layer=dict(type='str',),
        client_id=dict(type='str', required=True),
        client_name=dict(type='str',),
        client_secret=dict(type='str', no_log=True,),
        configpb_attributes=dict(type='dict',),
        description=dict(type='str',),
        enable_secret_rotation=dict(type='bool',),
        enabled_components=dict(type='list', elements='dict',),
        issuer_url=dict(type='str',),
        name=dict(type='str', required=True),
        registered_at=dict(type='int',),
        scopes=dict(type='list', elements='str',),
        secret_rotated_at=dict(type='int',),
        tenant_ref=dict(type='str',),
        tls_config=dict(type='dict',),
        token_endpoint=dict(type='str', required=True),
        type=dict(type='str', required=True),
        url=dict(type='str',),
        uuid=dict(type='str',),
    )
    if HAS_REQUESTS:
        argument_specs.update(avi_common_argument_spec())
    module = AnsibleModule(
        argument_spec=argument_specs, supports_check_mode=True)
    if not HAS_REQUESTS:
        return module.fail_json(msg=(
            'Python requests package is not installed. '
            'For installation instructions, visit https://pypi.org/project/requests.'))
    return avi_ansible_api(module, 'oauth2clientcredentials',
                           {'client_secret'})


if __name__ == '__main__':
    main()
