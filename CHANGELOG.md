# Changelog

## 32.2.1

### Bug Fixes
- When a module updates an object with a PUT (the default avi_api_update_method), every field the playbook leaves out now keeps the value already on the controller, also inside sub-objects. Before, this was done only for top-level fields, so setting only some fields of a sub-object (for example portal_configuration in avi_systemconfiguration) reset the others, such as http_port and https_port. Lists are still replaced as a whole. To remove a field, set it to `state: absent`.

## 32.1.6

### deprecated_features
- **deprecated**: avi_pulse_registration
  - removed_in: "32.1.6"
  - why: "Starting with controller version 32.1.1, registration and subscription are handled separately. Therefore, separate modules were introduced for registration and subscription."
  - alternative: "Use avi_cloud_console_registration for registration and avi_cloud_console_license_subscription for subscription instead."

## 30.2.6

### Enhancements
- **Documentation Updates**:
  - Added comprehensive Support section in README with information about Red Hat Ansible Certified Content
  - Updated README with improved examples and better formatting
  - Enhanced collection documentation with support and troubleshooting information
  - Updated LICENSE and NOTICE files for proper compliance

- **Module Improvements**:
  - Fixed Service Engine (SE) creation issues
  - Enhanced SE data vnics update functionality
  - Improved SAML API session handling
  - Updated Federation checkpoint module
  - Enhanced Ping Access Agent module
  - Improved deploy_se and verify_se modules

### Bug Fixes
- Fixed multiple ansible-lint issues across all modules and roles
- Resolved ansible-test sanity validation-module errors
- Fixed doc-default-does-not-match-spec issues
- Corrected shellcheck issues in shell scripts
- Fixed shebang issues in templates and scripts
- Resolved pep8 and pylint compliance issues
- Corrected line-ending issues in configuration files


## 30.2.5
- Initial release of the VMware Avi collection
