import logging

logger = logging.getLogger("support")
anthropic_client = None  # anthropic.Anthropic()
segment = None           # segment analytics client
db = None                # database handle
