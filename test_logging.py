# Test logging functionality
import sys
import os

# Add src to path so we can import our modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from loguru import logger

# Remove default logger and add a new one with our configuration
logger.remove()
logger.add(
    sys.stdout,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name} | {function}:{line} | {message}",
    level="DEBUG",
    colorize=True
)

# Test different log levels
logger.debug("This is a debug message")
logger.info("This is an info message")
logger.warning("This is a warning message")
logger.error("This is an error message")

print("\nIf you can see the log messages above, logging is working correctly!")