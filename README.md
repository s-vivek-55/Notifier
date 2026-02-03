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

- **Optimized Batch Queries**: Fetches 247+ users in 5-10 seconds (previously 10 minutes)
- **Intelligent Caching**: 24-hour cache reduces subsequent runs to < 1 second
- **60-120x Performance Improvement**: Single API call instead of hundreds
- Automatic cache management with configurable TTL
- Built-in retry mechanisms and fallback strategies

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

## Performance Documentation

For detailed information about performance optimizations:

- **[PERFORMANCE_OPTIMIZATION.md](PERFORMANCE_OPTIMIZATION.md)** - Technical details on 60-120x performance improvements
- **[DEMO_PRESENTATION.md](DEMO_PRESENTATION.md)** - High-level overview and business impact

4. Contact support team for assistance
