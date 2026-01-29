# SN-Notifier

## Overview

SN-Notifier is an automated notification system that monitors change requests in the ticketing system and sends timely email notifications to relevant stakeholders. The application helps teams stay informed about overdue or pending change requests, ensuring timely action and improved workflow management.

## What It Does

The application provides automated monitoring and notification capabilities:

- **Monitors Change Requests**: Automatically tracks change requests that require attention
- **Sends Email Notifications**: Delivers customized alerts to assigned team members and their supervisors
- **Supports Multiple Users**: Can track items for specific users or entire groups
- **Secure Authentication**: Uses industry-standard authentication protocols for secure access
- **Optimized Performance**: Implements intelligent caching to ensure efficient operation
- **Scheduled Execution**: Runs automatically on a configured schedule for continuous monitoring

## Key Features

### ✅ System Integration

- Secure authentication with automatic credential management
- Retrieves change requests based on group assignments
- Filters by groups and individual users
- Supports flexible query configurations

### ✅ Email Notifications

- Multiple email delivery options
- Professional HTML-formatted notifications
- Escalation to supervisors when needed
- Configurable notification rules

### ✅ Performance & Reliability

- Efficient caching to minimize system load
- Automatic cache management
- Built-in retry mechanisms

### ✅ Monitoring & Logging

- Comprehensive activity logging
- Daily log organization
- Diagnostic mode for troubleshooting

### ✅ Enterprise Deployment

- Containerized application for consistent deployment
- Scheduled automation support
- Manual execution capability
- Persistent storage for logs and cache

## Project Structure

```
SN-Notifier/
├── py/                          # Application code
│   ├── app.py                   # Main application entry point
│   ├── util.py                  # Core utilities
│   ├── getSnAccess.py           # Authentication client
│   ├── loadConfig.py            # Configuration loader
│   ├── requirements.txt         # Dependencies
│   ├── .env                     # Environment configuration (not in version control)
│   ├── cache/                   # Cache directory
│   └── logs/                    # Application logs
├── cicd/                        # Deployment files
│   ├── Dockerfile               # Container definition
│   ├── Jenkinsfile              # Pipeline configuration
│   └── k8s/                     # Orchestration manifests
│       ├── cronjob.yaml         # Scheduled execution
│       ├── manual-pod.yaml      # Manual execution
│       ├── pvc.yaml             # Storage configuration
│       └── README.md            # Deployment guide
└── README.md                    # This file
```

## Prerequisites

- Appropriate system access and credentials
- Email delivery infrastructure
- Container orchestration platform (for automated deployment)

## Configuration

### Environment Variables

The application uses environment-based configuration for flexibility and security. Configuration includes:

- **System Credentials**: Authentication details for secure system access
- **Email Settings**: Email delivery configuration and sender information
- **Monitoring Scope**: User groups and individuals to monitor
- **Performance Tuning**: Cache duration and optimization settings
- **Logging Preferences**: Debug mode and log retention settings

All sensitive configuration values are stored in environment variables and are not committed to version control

### Local Development

1. **Clone the repository**

   ```bash
   git clone <repository-url>
   cd SN-Notifier
   ```

2. **Set up the environment**

   ```bash
   cd py
   cp .env.example .env
   # Edit .env with your configuration
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application**
   Deployment

The application supports multiple deployment models:

### Development Environment

- Local execution for testing and development
- Configuration through environment files
- Manual execution with configurable parameters

### Production Environment

- Containerized deployment for consistency
- Scheduled automated execution
- Manual triggering capability for on-demand runs
- Persistent storage for logs and operational data

For detailed deployment instructions, contact the support teamal has access to ServiceNow 2. **No Notifications Sent**: Check that assignment groups are correctly configured and contain active change requests 3. **Email Delivery Failures**: Verify SMTP settings or Outlook configuration 4. **Cache Issues**: Clear cache by deleting files in `py/cache/` directory

### Debug Mode

Enable debug mode for verbose logging:

```env
DEBUG_MODE=true
```

## Support & Contact

For questions, issues, or feature requests, please contact:

**Name**: S.Vivek, V.Thirupathi Swamy
**Email**: Sompalli.VivekChowdary@lumen.com

---

## License

[Specify your license here]
Securely authenticates with the ticketing system using configured credentials 2. **Data Retrieval**: Queries for overdue change requests based on configured groups or specific users 3. **User Lookup**: Identifies assignees and their supervisors for each change request 4. **Notification Generation**: Creates formatted email notifications with relevant details 5. **Delivery**: Sends notifications to appropriate stakeholders 6. **Logging**: Records all activities and errors for audit and troubleshooting 3. Make your changes 4. Submit & Monitoring

The application maintains detailed logs organized by date. Logs include:

- System interactions and responses
- Notifications sent
- Errors and warnings
- Detailed diagnostic information (when debug mode is enabled)

## Troubleshooting

For assistance with issues:

1. Review application logs for error messages
2. Verify configuration settings
3. Check network connectivity
4. Contact support team for assistance
