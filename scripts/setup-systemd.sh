#!/bin/bash
# Setup script for Legal Document Processor systemd service
# This script helps configure the service after installation

set -e

# Configuration
SERVICE_NAME="legal-document-processor"
CONFIG_DIR="/etc/legal-document-processor"
LOG_DIR="/var/log/legal-document-processor"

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

# Check if running as root
check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_error "This script must be run as root (use sudo)"
        exit 1
    fi
}

# Check if service is installed
check_service_installed() {
    if ! systemctl list-unit-files | grep -q "$SERVICE_NAME.service"; then
        log_error "Service $SERVICE_NAME is not installed"
        log_info "Please run the installation script first: sudo ./scripts/install.sh"
        exit 1
    fi
}

# Interactive configuration
configure_service() {
    log_info "Configuring Legal Document Processor service..."
    
    # Check if config file exists
    if [[ ! -f "$CONFIG_DIR/environment" ]]; then
        log_error "Configuration file not found at $CONFIG_DIR/environment"
        log_info "Please run the installation script first: sudo ./scripts/install.sh"
        exit 1
    fi
    
    echo
    log_info "Current configuration file: $CONFIG_DIR/environment"
    
    # Ask if user wants to edit the configuration
    read -p "Do you want to edit the configuration now? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        # Determine which editor to use
        if command -v nano &> /dev/null; then
            EDITOR="nano"
        elif command -v vim &> /dev/null; then
            EDITOR="vim"
        elif command -v vi &> /dev/null; then
            EDITOR="vi"
        else
            log_error "No suitable editor found (nano, vim, or vi)"
            exit 1
        fi
        
        log_info "Opening configuration file with $EDITOR..."
        $EDITOR "$CONFIG_DIR/environment"
    fi
    
    # Validate configuration
    log_info "Validating configuration..."
    
    # Source the config file to check for required variables
    set +e  # Don't exit on error for validation
    source "$CONFIG_DIR/environment"
    
    local config_valid=true
    
    if [[ -z "$LEGAL_DOC_PROCESSOR_WATCH_DIR" ]]; then
        log_error "LEGAL_DOC_PROCESSOR_WATCH_DIR is not set"
        config_valid=false
    elif [[ ! -d "$LEGAL_DOC_PROCESSOR_WATCH_DIR" ]]; then
        log_error "Watch directory does not exist: $LEGAL_DOC_PROCESSOR_WATCH_DIR"
        config_valid=false
    fi
    
    if [[ -z "$LEGAL_DOC_PROCESSOR_OPENAI_API_KEY" ]] || [[ "$LEGAL_DOC_PROCESSOR_OPENAI_API_KEY" == "sk-your-openai-api-key-here" ]]; then
        log_error "LEGAL_DOC_PROCESSOR_OPENAI_API_KEY is not set or still has default value"
        config_valid=false
    fi
    
    set -e  # Re-enable exit on error
    
    if [[ "$config_valid" == "false" ]]; then
        log_error "Configuration validation failed"
        log_info "Please edit $CONFIG_DIR/environment and fix the issues above"
        exit 1
    fi
    
    log_success "Configuration validation passed"
}

# Enable and start service
start_service() {
    log_info "Enabling and starting the service..."
    
    # Enable service to start on boot
    systemctl enable "$SERVICE_NAME"
    log_success "Service enabled for auto-start on boot"
    
    # Start the service
    systemctl start "$SERVICE_NAME"
    log_success "Service started"
    
    # Wait a moment for service to initialize
    sleep 2
    
    # Check service status
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        log_success "Service is running successfully"
    else
        log_error "Service failed to start"
        log_info "Check the service status: sudo systemctl status $SERVICE_NAME"
        log_info "Check the logs: sudo journalctl -u $SERVICE_NAME -f"
        exit 1
    fi
}

# Show service status and useful commands
show_status() {
    log_info "Service Status:"
    systemctl status "$SERVICE_NAME" --no-pager -l
    
    echo
    log_info "Useful commands:"
    echo "  View logs:           sudo journalctl -u $SERVICE_NAME -f"
    echo "  View recent logs:    sudo journalctl -u $SERVICE_NAME --since '1 hour ago'"
    echo "  Restart service:     sudo systemctl restart $SERVICE_NAME"
    echo "  Stop service:        sudo systemctl stop $SERVICE_NAME"
    echo "  Disable service:     sudo systemctl disable $SERVICE_NAME"
    echo "  Edit configuration:  sudo nano $CONFIG_DIR/environment"
    echo "  Reload after config: sudo systemctl restart $SERVICE_NAME"
    
    echo
    log_info "Log files are also available at: $LOG_DIR/"
}

# Test the service
test_service() {
    log_info "Testing the service..."
    
    # Create a test file in the watch directory
    source "$CONFIG_DIR/environment"
    
    if [[ -n "$LEGAL_DOC_PROCESSOR_WATCH_DIR" ]] && [[ -d "$LEGAL_DOC_PROCESSOR_WATCH_DIR" ]]; then
        local test_file="$LEGAL_DOC_PROCESSOR_WATCH_DIR/SCAN-test-$(date +%s).txt"
        
        echo "This is a test file created by the setup script" > "$test_file"
        log_info "Created test file: $test_file"
        
        log_info "Watch the logs to see if the file is detected:"
        log_info "sudo journalctl -u $SERVICE_NAME -f"
        
        echo
        read -p "Press Enter to continue after checking the logs..."
        
        # Clean up test file
        if [[ -f "$test_file" ]]; then
            rm "$test_file"
            log_info "Cleaned up test file"
        fi
    else
        log_warning "Cannot create test file - watch directory not configured or doesn't exist"
    fi
}

# Main setup function
main() {
    log_info "Setting up Legal Document Processor systemd service..."
    
    check_root
    check_service_installed
    configure_service
    start_service
    show_status
    
    echo
    read -p "Do you want to run a quick test? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        test_service
    fi
    
    log_success "Setup completed successfully!"
    log_info "The service is now running and will start automatically on boot"
}

# Handle script arguments
case "${1:-setup}" in
    setup)
        main
        ;;
    status)
        check_root
        check_service_installed
        show_status
        ;;
    test)
        check_root
        check_service_installed
        test_service
        ;;
    *)
        echo "Usage: $0 [setup|status|test]"
        echo "  setup  - Configure and start the service (default)"
        echo "  status - Show service status and useful commands"
        echo "  test   - Test the service with a sample file"
        exit 1
        ;;
esac