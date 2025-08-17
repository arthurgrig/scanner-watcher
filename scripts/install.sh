#!/bin/bash
# Installation script for Legal Document Processor
# This script installs the daemon as a systemd service

set -e

# Configuration
SERVICE_NAME="legal-document-processor"
SERVICE_USER="legal-processor"
SERVICE_GROUP="legal-processor"
INSTALL_DIR="/opt/legal-document-processor"
CONFIG_DIR="/etc/legal-document-processor"
LOG_DIR="/var/log/legal-document-processor"
RUN_DIR="/var/run/legal-document-processor"
DATA_DIR="/opt/legal-document-processor/data"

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

# Check system requirements
check_requirements() {
    log_info "Checking system requirements..."
    
    # Check if systemd is available
    if ! command -v systemctl &> /dev/null; then
        log_error "systemctl not found. This system doesn't appear to use systemd."
        exit 1
    fi
    
    # Check if Python 3.12 is available
    if ! command -v python3.12 &> /dev/null; then
        log_error "Python 3.12 not found. Please install Python 3.12 first."
        log_info "Ubuntu/Debian: sudo apt install python3.12 python3.12-pip python3.12-venv"
        log_info "RHEL/CentOS: sudo dnf install python3.12 python3.12-pip"
        exit 1
    fi
    
    # Check if pip is available
    if ! python3.12 -m pip --version &> /dev/null; then
        log_error "pip for Python 3.12 not found. Please install python3.12-pip."
        exit 1
    fi
    
    log_success "System requirements check passed"
}

# Create system user and group
create_user() {
    log_info "Creating system user and group..."
    
    if ! getent group "$SERVICE_GROUP" > /dev/null 2>&1; then
        groupadd --system "$SERVICE_GROUP"
        log_success "Created group: $SERVICE_GROUP"
    else
        log_info "Group $SERVICE_GROUP already exists"
    fi
    
    if ! getent passwd "$SERVICE_USER" > /dev/null 2>&1; then
        useradd --system --gid "$SERVICE_GROUP" --home-dir "$INSTALL_DIR" \
                --shell /bin/false --comment "Legal Document Processor" "$SERVICE_USER"
        log_success "Created user: $SERVICE_USER"
    else
        log_info "User $SERVICE_USER already exists"
    fi
}

# Create directories
create_directories() {
    log_info "Creating directories..."
    
    # Create main directories
    mkdir -p "$INSTALL_DIR"
    mkdir -p "$CONFIG_DIR"
    mkdir -p "$LOG_DIR"
    mkdir -p "$RUN_DIR"
    mkdir -p "$DATA_DIR"
    
    # Set ownership and permissions
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR"
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$LOG_DIR"
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$RUN_DIR"
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$DATA_DIR"
    chown root:root "$CONFIG_DIR"
    
    chmod 755 "$INSTALL_DIR"
    chmod 755 "$CONFIG_DIR"
    chmod 755 "$LOG_DIR"
    chmod 755 "$RUN_DIR"
    chmod 755 "$DATA_DIR"
    
    log_success "Created directories"
}

# Install Python application
install_application() {
    log_info "Installing Python application..."
    
    # Create virtual environment
    python3.12 -m venv "$INSTALL_DIR/venv"
    
    # Activate virtual environment and install application
    source "$INSTALL_DIR/venv/bin/activate"
    
    # Upgrade pip
    pip install --upgrade pip
    
    # Install the application
    if [[ -f "pyproject.toml" ]]; then
        # Install from source
        pip install .
        log_success "Installed application from source"
    else
        log_error "pyproject.toml not found. Please run this script from the project root directory."
        exit 1
    fi
    
    # Copy source code to install directory
    cp -r legal_document_processor "$INSTALL_DIR/"
    cp -r requirements.txt "$INSTALL_DIR/" 2>/dev/null || true
    cp -r pyproject.toml "$INSTALL_DIR/"
    
    # Set ownership
    chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR"
    
    deactivate
    
    log_success "Application installed"
}

# Install systemd service
install_service() {
    log_info "Installing systemd service..."
    
    # Copy service file
    if [[ -f "systemd/legal-document-processor.service" ]]; then
        cp "systemd/legal-document-processor.service" "/etc/systemd/system/"
        chmod 644 "/etc/systemd/system/legal-document-processor.service"
        log_success "Copied systemd service file"
    else
        log_error "systemd service file not found at systemd/legal-document-processor.service"
        exit 1
    fi
    
    # Reload systemd
    systemctl daemon-reload
    log_success "Reloaded systemd configuration"
}

# Create configuration files
create_config() {
    log_info "Creating configuration files..."
    
    # Create environment file template
    cat > "$CONFIG_DIR/environment" << 'EOF'
# Legal Document Processor Environment Configuration
# Copy this file and customize the values below

# Required: Directory to watch for new files
LEGAL_DOC_PROCESSOR_WATCH_DIR=/path/to/watch/directory

# Required: OpenAI API key for document classification
LEGAL_DOC_PROCESSOR_OPENAI_API_KEY=sk-your-openai-api-key-here

# Optional: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
LEGAL_DOC_PROCESSOR_LOG_LEVEL=INFO

# Optional: Temporary directory for processing
LEGAL_DOC_PROCESSOR_TEMP_DIR=/tmp/legal_doc_processor

# Optional: Number of retry attempts for API calls
LEGAL_DOC_PROCESSOR_RETRY_ATTEMPTS=3

# Optional: API request timeout in seconds
LEGAL_DOC_PROCESSOR_API_TIMEOUT=30
EOF
    
    chmod 640 "$CONFIG_DIR/environment"
    chown root:"$SERVICE_GROUP" "$CONFIG_DIR/environment"
    
    log_success "Created configuration template at $CONFIG_DIR/environment"
    log_warning "Please edit $CONFIG_DIR/environment with your actual configuration values"
}

# Create log rotation configuration
create_logrotate() {
    log_info "Creating log rotation configuration..."
    
    cat > "/etc/logrotate.d/legal-document-processor" << EOF
$LOG_DIR/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 $SERVICE_USER $SERVICE_GROUP
    postrotate
        systemctl reload legal-document-processor.service > /dev/null 2>&1 || true
    endscript
}
EOF
    
    log_success "Created log rotation configuration"
}

# Display post-installation instructions
show_instructions() {
    log_success "Installation completed successfully!"
    echo
    log_info "Next steps:"
    echo "1. Edit the configuration file:"
    echo "   sudo nano $CONFIG_DIR/environment"
    echo
    echo "2. Set your OpenAI API key and watch directory in the configuration file"
    echo
    echo "3. Enable the service to start on boot:"
    echo "   sudo systemctl enable $SERVICE_NAME"
    echo
    echo "4. Start the service:"
    echo "   sudo systemctl start $SERVICE_NAME"
    echo
    echo "5. Check service status:"
    echo "   sudo systemctl status $SERVICE_NAME"
    echo
    echo "6. View logs:"
    echo "   sudo journalctl -u $SERVICE_NAME -f"
    echo
    log_info "Service management commands:"
    echo "   sudo systemctl start $SERVICE_NAME     # Start the service"
    echo "   sudo systemctl stop $SERVICE_NAME      # Stop the service"
    echo "   sudo systemctl restart $SERVICE_NAME   # Restart the service"
    echo "   sudo systemctl status $SERVICE_NAME    # Check status"
    echo "   sudo systemctl enable $SERVICE_NAME    # Enable auto-start"
    echo "   sudo systemctl disable $SERVICE_NAME   # Disable auto-start"
    echo
    log_info "Configuration file location: $CONFIG_DIR/environment"
    log_info "Log files location: $LOG_DIR/"
    log_info "Application location: $INSTALL_DIR/"
}

# Main installation function
main() {
    log_info "Starting Legal Document Processor installation..."
    
    check_root
    check_requirements
    create_user
    create_directories
    install_application
    install_service
    create_config
    create_logrotate
    show_instructions
    
    log_success "Installation completed!"
}

# Handle script arguments
case "${1:-install}" in
    install)
        main
        ;;
    uninstall)
        log_info "Uninstalling Legal Document Processor..."
        systemctl stop "$SERVICE_NAME" 2>/dev/null || true
        systemctl disable "$SERVICE_NAME" 2>/dev/null || true
        rm -f "/etc/systemd/system/$SERVICE_NAME.service"
        systemctl daemon-reload
        userdel "$SERVICE_USER" 2>/dev/null || true
        groupdel "$SERVICE_GROUP" 2>/dev/null || true
        rm -rf "$INSTALL_DIR"
        rm -rf "$LOG_DIR"
        rm -rf "$RUN_DIR"
        rm -f "/etc/logrotate.d/$SERVICE_NAME"
        log_warning "Configuration files in $CONFIG_DIR were preserved"
        log_success "Uninstallation completed"
        ;;
    *)
        echo "Usage: $0 [install|uninstall]"
        echo "  install   - Install the service (default)"
        echo "  uninstall - Remove the service and files"
        exit 1
        ;;
esac