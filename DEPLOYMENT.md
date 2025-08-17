# Legal Document Processor - Deployment Guide

This guide covers deploying the Legal Document Processor as a systemd service on Linux systems.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Service Management](#service-management)
- [Monitoring and Logging](#monitoring-and-logging)
- [Troubleshooting](#troubleshooting)
- [Security Considerations](#security-considerations)
- [Uninstallation](#uninstallation)

## Prerequisites

### System Requirements

- **Operating System**: Linux with systemd (Ubuntu 20.04+, RHEL 8+, CentOS 8+, Debian 11+)
- **Python**: Python 3.12 or higher
- **Memory**: Minimum 512MB RAM, recommended 1GB+
- **Storage**: At least 1GB free space for application and logs
- **Network**: Internet access for OpenAI API calls

### Required Packages

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install python3.12 python3.12-pip python3.12-venv python3.12-dev
sudo apt install libmagic1 libmagic-dev  # For file type detection
```

**RHEL/CentOS/Fedora:**
```bash
sudo dnf install python3.12 python3.12-pip python3.12-devel
sudo dnf install file-devel  # For file type detection
```

### OpenAI API Key

You'll need an OpenAI API key with access to GPT-4 models:
1. Sign up at [OpenAI Platform](https://platform.openai.com/)
2. Create an API key at [API Keys page](https://platform.openai.com/api-keys)
3. Ensure your account has sufficient credits

## Installation

### Automated Installation

1. **Download the project:**
   ```bash
   git clone <repository-url>
   cd legal-document-processor
   ```

2. **Run the installation script:**
   ```bash
   sudo ./scripts/install.sh
   ```

   This script will:
   - Create a system user (`legal-processor`)
   - Create necessary directories
   - Install the Python application in a virtual environment
   - Install the systemd service
   - Create configuration templates
   - Set up log rotation

### Manual Installation

If you prefer manual installation or need to customize the process:

1. **Create system user:**
   ```bash
   sudo groupadd --system legal-processor
   sudo useradd --system --gid legal-processor --home-dir /opt/legal-document-processor \
                --shell /bin/false --comment "Legal Document Processor" legal-processor
   ```

2. **Create directories:**
   ```bash
   sudo mkdir -p /opt/legal-document-processor
   sudo mkdir -p /etc/legal-document-processor
   sudo mkdir -p /var/log/legal-document-processor
   sudo mkdir -p /var/run/legal-document-processor
   ```

3. **Install the application:**
   ```bash
   sudo python3.12 -m venv /opt/legal-document-processor/venv
   sudo /opt/legal-document-processor/venv/bin/pip install .
   sudo cp -r legal_document_processor /opt/legal-document-processor/
   ```

4. **Install systemd service:**
   ```bash
   sudo cp systemd/legal-document-processor.service /etc/systemd/system/
   sudo systemctl daemon-reload
   ```

5. **Set permissions:**
   ```bash
   sudo chown -R legal-processor:legal-processor /opt/legal-document-processor
   sudo chown -R legal-processor:legal-processor /var/log/legal-document-processor
   sudo chown -R legal-processor:legal-processor /var/run/legal-document-processor
   ```

## Configuration

### Environment Configuration

1. **Copy the example configuration:**
   ```bash
   sudo cp config/environment.example /etc/legal-document-processor/environment
   ```

2. **Edit the configuration:**
   ```bash
   sudo nano /etc/legal-document-processor/environment
   ```

3. **Set required variables:**
   ```bash
   # Required: Directory to watch for new files
   LEGAL_DOC_PROCESSOR_WATCH_DIR=/path/to/your/scan/directory
   
   # Required: OpenAI API key
   LEGAL_DOC_PROCESSOR_OPENAI_API_KEY=sk-your-actual-api-key-here
   
   # Optional: Logging level
   LEGAL_DOC_PROCESSOR_LOG_LEVEL=INFO
   ```

4. **Set proper permissions:**
   ```bash
   sudo chmod 640 /etc/legal-document-processor/environment
   sudo chown root:legal-processor /etc/legal-document-processor/environment
   ```

### Configuration Options

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `LEGAL_DOC_PROCESSOR_WATCH_DIR` | Yes | - | Directory to monitor for new files |
| `LEGAL_DOC_PROCESSOR_OPENAI_API_KEY` | Yes | - | OpenAI API key for document classification |
| `LEGAL_DOC_PROCESSOR_LOG_LEVEL` | No | INFO | Logging verbosity (DEBUG, INFO, WARNING, ERROR, CRITICAL) |
| `LEGAL_DOC_PROCESSOR_TEMP_DIR` | No | /tmp/legal_doc_processor | Temporary directory for processing |
| `LEGAL_DOC_PROCESSOR_RETRY_ATTEMPTS` | No | 3 | Number of API retry attempts |
| `LEGAL_DOC_PROCESSOR_API_TIMEOUT` | No | 30 | API request timeout in seconds |

### Watch Directory Setup

The watch directory must:
- Exist and be readable by the `legal-processor` user
- Have sufficient space for file processing
- Be accessible to users who will place files there

Example setup:
```bash
# Create watch directory
sudo mkdir -p /home/legal/scanned-documents

# Set permissions (adjust as needed for your users)
sudo chown legal-processor:legal-users /home/legal/scanned-documents
sudo chmod 775 /home/legal/scanned-documents

# Add users to the legal-users group
sudo usermod -a -G legal-users username
```

## Service Management

### Using the Setup Script

For easy configuration and startup:
```bash
sudo ./scripts/setup-systemd.sh
```

This interactive script will:
- Help you configure the service
- Validate the configuration
- Enable and start the service
- Show status and useful commands

### Manual Service Management

**Enable and start the service:**
```bash
sudo systemctl enable legal-document-processor
sudo systemctl start legal-document-processor
```

**Check service status:**
```bash
sudo systemctl status legal-document-processor
```

**Stop the service:**
```bash
sudo systemctl stop legal-document-processor
```

**Restart the service:**
```bash
sudo systemctl restart legal-document-processor
```

**Disable auto-start:**
```bash
sudo systemctl disable legal-document-processor
```

### Service Status Commands

**Check if service is running:**
```bash
systemctl is-active legal-document-processor
```

**Check if service is enabled:**
```bash
systemctl is-enabled legal-document-processor
```

**View service configuration:**
```bash
systemctl show legal-document-processor
```

## Monitoring and Logging

### Log Locations

- **System logs**: `journalctl -u legal-document-processor`
- **Application logs**: `/var/log/legal-document-processor/`
- **Service logs**: Available through systemd journal

### Viewing Logs

**Real-time logs:**
```bash
sudo journalctl -u legal-document-processor -f
```

**Recent logs:**
```bash
sudo journalctl -u legal-document-processor --since "1 hour ago"
```

**Logs from specific date:**
```bash
sudo journalctl -u legal-document-processor --since "2024-01-01" --until "2024-01-02"
```

**Application log files:**
```bash
sudo tail -f /var/log/legal-document-processor/application.log
```

### Log Rotation

Log rotation is automatically configured via `/etc/logrotate.d/legal-document-processor`:
- Daily rotation
- Keep 30 days of logs
- Compress old logs
- Reload service after rotation

### Monitoring Service Health

**Create a monitoring script:**
```bash
#!/bin/bash
# /usr/local/bin/check-legal-processor.sh

SERVICE="legal-document-processor"

if ! systemctl is-active --quiet $SERVICE; then
    echo "ERROR: $SERVICE is not running"
    # Send alert (email, Slack, etc.)
    exit 1
fi

echo "OK: $SERVICE is running"
exit 0
```

**Add to cron for regular checks:**
```bash
# Check every 5 minutes
*/5 * * * * /usr/local/bin/check-legal-processor.sh
```

## Troubleshooting

### Common Issues

**Service fails to start:**
1. Check configuration: `sudo systemctl status legal-document-processor`
2. Verify environment file: `sudo cat /etc/legal-document-processor/environment`
3. Check permissions on watch directory
4. Verify OpenAI API key is valid

**Files not being processed:**
1. Ensure files start with "SCAN-"
2. Check watch directory permissions
3. Verify service is running: `systemctl is-active legal-document-processor`
4. Check logs for errors: `sudo journalctl -u legal-document-processor -f`

**API errors:**
1. Verify OpenAI API key is correct
2. Check API quota and billing
3. Test API connectivity: `curl -H "Authorization: Bearer $API_KEY" https://api.openai.com/v1/models`

**Permission errors:**
1. Check file ownership: `ls -la /opt/legal-document-processor`
2. Verify service user permissions: `sudo -u legal-processor ls /path/to/watch/dir`
3. Check SELinux/AppArmor policies if applicable

### Debug Mode

Enable debug logging:
1. Edit configuration: `LEGAL_DOC_PROCESSOR_LOG_LEVEL=DEBUG`
2. Restart service: `sudo systemctl restart legal-document-processor`
3. Monitor logs: `sudo journalctl -u legal-document-processor -f`

### Service Recovery

If the service becomes unresponsive:
```bash
# Force stop
sudo systemctl kill legal-document-processor

# Clean up any remaining processes
sudo pkill -f legal-document-processor

# Restart
sudo systemctl start legal-document-processor
```

## Security Considerations

### File Permissions

The service runs with minimal privileges:
- Dedicated system user (`legal-processor`)
- No shell access
- Limited file system access
- Temporary file isolation

### API Key Security

- Store API key in environment file with restricted permissions (640)
- Never log API keys or responses
- Rotate API keys regularly
- Monitor API usage for unauthorized access

### Network Security

- Service only makes outbound HTTPS connections to OpenAI API
- No inbound network connections required
- Consider firewall rules if needed

### File System Security

- Watch directory should have appropriate access controls
- Processed files maintain original permissions
- Temporary files are securely created and cleaned up

## Uninstallation

### Automated Uninstallation

```bash
sudo ./scripts/install.sh uninstall
```

This will:
- Stop and disable the service
- Remove the service user and group
- Delete application files
- Remove systemd service file
- Preserve configuration files

### Manual Uninstallation

1. **Stop and disable service:**
   ```bash
   sudo systemctl stop legal-document-processor
   sudo systemctl disable legal-document-processor
   ```

2. **Remove service file:**
   ```bash
   sudo rm /etc/systemd/system/legal-document-processor.service
   sudo systemctl daemon-reload
   ```

3. **Remove user and group:**
   ```bash
   sudo userdel legal-processor
   sudo groupdel legal-processor
   ```

4. **Remove files:**
   ```bash
   sudo rm -rf /opt/legal-document-processor
   sudo rm -rf /var/log/legal-document-processor
   sudo rm -rf /var/run/legal-document-processor
   sudo rm /etc/logrotate.d/legal-document-processor
   ```

5. **Optionally remove configuration:**
   ```bash
   sudo rm -rf /etc/legal-document-processor
   ```

## Support

For issues and questions:
1. Check the logs first: `sudo journalctl -u legal-document-processor -f`
2. Review this documentation
3. Check the project's issue tracker
4. Ensure your system meets all prerequisites

## Version Information

- Service Version: 1.0.0
- Python Requirement: 3.12+
- Systemd Requirement: 230+
- Last Updated: 2024-01-01