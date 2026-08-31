"""class and methods for logs handling."""

import logging
import colorlog

class Logger():
    """class def handling logs."""

    @staticmethod
    def basic_config():
        """Configure logging with colors."""
        formatter = colorlog.ColoredFormatter(
            "%(log_color)s%(asctime)s:%(process)d:%(levelname)s:%(message)s",
            datefmt=None,
            reset=True,
            log_colors={
                'DEBUG':    'white',
                'INFO':     'green',
                'WARNING':  'yellow',
                'ERROR':    'red',
                'CRITICAL': 'red',
            }
        )

        handler = logging.StreamHandler()
        handler.setFormatter(formatter)

        logger = logging.getLogger()
        logger.setLevel(logging.DEBUG)
        logger.addHandler(handler)

    @staticmethod
    def info(message):
        """Display info logs."""
        logging.info(message)

    @staticmethod
    def warning(message):
        """Display warning logs."""
        logging.warning(message)

    @staticmethod
    def debug(message):
        """Display debug logs."""
        logging.debug(message)

    @staticmethod
    def error(message):
        """Display error logs."""
        logging.error(message)

# Initialize logging with colors
Logger.basic_config()
