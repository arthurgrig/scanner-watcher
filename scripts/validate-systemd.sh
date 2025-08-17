#!/bin/bash
# Validation script for Legal Document Processor systemd configuration
# This script validates the systemd service configuration without installing

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Validate systemd service file
validate_service_file() {
    log_info "Validating systemd service file..."
    
    local service_file="systemd/legal-document-processor.service"
    
    if [[ ! -f "$service_file" ]]; then
        log_error "Service file not found: $service_file"
        return 1
    fi
    
    # Check if systemd-analyze is available
    if ! command -v systemd-analyze &> /dev/null; then
        log_warning "systemd-analyze not available, skipping syntax validation"
    else
        # Validate service file syntax
        if systemd-analyze verify "$service_file" 2>/dev/null; then
            log_success "Service file syntax is valid"
        else
            log_error "Service file has syntax errors"
            systemd-analyze verify "$service_file"
            return 1
        fi
    fi
    
    # Check required sections and keys
    local required_sections=("Unit" "Service" "Install")
    local required_unit_keys=("Description" "After")
    local required_service_keys=("Type" "User" "ExecStart" "ExecStop")
    local required_install_keys=("WantedBy")
    
    for section in "${required_sections[@]}"; do
        if ! grep -q "^\[$section\]" "$service_file"; then
            log_error "Missing required section: [$section]"
            return 1
        fi
    done
    
    for key in "${required_unit_keys[@]}"; do
        if ! grep -q "^$key=" "$service_file"; then
            log_error "Missing required Unit key: $key"
            return 1
        fi
    done
    
    for key in "${required_service_keys[@]}"; do
        if ! grep -q "^$key=" "$service_file"; then
            log_error "Missing required Service key: $key"
            return 1
        fi
    done
    
    for key in "${required_install_keys[@]}"; do
        if ! grep -q "^$key=" "$service_file"; then
            log_error "Missing required Install key: $key"
            return 1
        fi
    done
    
    log_success "Service file structure validation passed"
}

# Validate installation script
validate_install_script() {
    log_info "Validating installation script..."
    
    local install_script="scripts/install.sh"
    
    if [[ ! -f "$install_script" ]]; then
        log_error "Installation script not found: $install_script"
        return 1
    fi
    
    if [[ ! -x "$install_script" ]]; then
        log_error "Installation script is not executable"
        return 1
    fi
    
    # Check for required functions
    local required_functions=("check_root" "check_requirements" "create_user" "install_application" "install_service")
    
    for func in "${required_functions[@]}"; do
        if ! grep -q "^$func()" "$install_script"; then
            log_error "Missing required function in install script: $func"
            return 1
        fi
    done
    
    log_success "Installation script validation passed"
}

# Validate setup script
validate_setup_script() {
    log_info "Validating setup script..."
    
    local setup_script="scripts/setup-systemd.sh"
    
    if [[ ! -f "$setup_script" ]]; then
        log_error "Setup script not found: $setup_script"
        return 1
    fi
    
    if [[ ! -x "$setup_script" ]]; then
        log_error "Setup script is not executable"
        return 1
    fi
    
    log_success "Setup script validation passed"
}

# Validate configuration template
validate_config_template() {
    log_info "Validating configuration template..."
    
    local config_template="config/environment.example"
    
    if [[ ! -f "$config_template" ]]; then
        log_error "Configuration template not found: $config_template"
        return 1
    fi
    
    # Check for required variables
    local required_vars=("LEGAL_DOC_PROCESSOR_WATCH_DIR" "LEGAL_DOC_PROCESSOR_OPENAI_API_KEY")
    
    for var in "${required_vars[@]}"; do
        if ! grep -q "^$var=" "$config_template"; then
            log_error "Missing required variable in config template: $var"
            return 1
        fi
    done
    
    log_success "Configuration template validation passed"
}

# Validate deployment documentation
validate_documentation() {
    log_info "Validating deployment documentation..."
    
    local doc_file="DEPLOYMENT.md"
    
    if [[ ! -f "$doc_file" ]]; then
        log_error "Deployment documentation not found: $doc_file"
        return 1
    fi
    
    # Check for required sections
    local required_sections=("Prerequisites" "Installation" "Configuration" "Service Management" "Troubleshooting")
    
    for section in "${required_sections[@]}"; do
        if ! grep -q "## $section" "$doc_file"; then
            log_error "Missing required section in documentation: $section"
            return 1
        fi
    done
    
    log_success "Documentation validation passed"
}

# Check Python application compatibility
validate_python_app() {
    log_info "Validating Python application compatibility..."
    
    # Check if main module exists
    if [[ ! -f "legal_document_processor/main.py" ]]; then
        log_error "Main application module not found: legal_document_processor/main.py"
        return 1
    fi
    
    # Check if the main module has the expected CLI interface
    if ! grep -q "def main()" "legal_document_processor/main.py"; then
        log_error "Main function not found in application"
        return 1
    fi
    
    # Check for daemon service module
    if [[ ! -f "legal_document_processor/services/daemon_service.py" ]]; then
        log_error "Daemon service module not found"
        return 1
    fi
    
    log_success "Python application validation passed"
}

# Main validation function
main() {
    log_info "Starting systemd configuration validation..."
    echo
    
    local validation_failed=false
    
    # Run all validations
    validate_service_file || validation_failed=true
    echo
    
    validate_install_script || validation_failed=true
    echo
    
    validate_setup_script || validation_failed=true
    echo
    
    validate_config_template || validation_failed=true
    echo
    
    validate_documentation || validation_failed=true
    echo
    
    validate_python_app || validation_failed=true
    echo
    
    # Final result
    if [[ "$validation_failed" == "true" ]]; then
        log_error "Validation failed - please fix the issues above"
        exit 1
    else
        log_success "All validations passed!"
        log_info "The systemd configuration is ready for deployment"
    fi
}

# Handle script arguments
case "${1:-validate}" in
    validate)
        main
        ;;
    service)
        validate_service_file
        ;;
    install)
        validate_install_script
        ;;
    setup)
        validate_setup_script
        ;;
    config)
        validate_config_template
        ;;
    docs)
        validate_documentation
        ;;
    app)
        validate_python_app
        ;;
    *)
        echo "Usage: $0 [validate|service|install|setup|config|docs|app]"
        echo "  validate - Run all validations (default)"
        echo "  service  - Validate systemd service file only"
        echo "  install  - Validate installation script only"
        echo "  setup    - Validate setup script only"
        echo "  config   - Validate configuration template only"
        echo "  docs     - Validate documentation only"
        echo "  app      - Validate Python application only"
        exit 1
        ;;
esac