# Test script to demonstrate logging configuration
import os
import sys
from loguru import logger

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Configure logging with the level from environment variables
logger.remove()
log_level = os.getenv('LOG_LEVEL', 'INFO')
logger.add(
    sys.stdout,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name} | {function}:{line} | {message}",
    level=log_level,
    colorize=True
)

# Test different log levels
logger.debug("This is a DEBUG message - you should see this if LOG_LEVEL=DEBUG")
logger.info("This is an INFO message - you should always see this")
logger.warning("This is a WARNING message")
logger.error("This is an ERROR message")

print(f"\nLog level is set to: {log_level}")
print("If you can see the DEBUG message above, logging is working correctly!")