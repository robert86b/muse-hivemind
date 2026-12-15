"""Constants for the Atlas hivemind connector."""

DOMAIN = "hivemind"
CONF_URL = "url"
DEFAULT_URL = "http://192.168.1.50:8791/claude-to-atlas"  # example; set your own in the setup screen

# Fixed by the integration, so the voice tools know which entity gates them.
SENSOR_ENTITY_ID = "sensor.atlas_message"

# The "Hass" prefix is required: the Claude Code Assist agent (claude_ha)
# only accepts proposed intents whose name starts with it.
INTENT_ASK = "HassHivemindAskAtlas"
INTENT_READ = "HassHivemindReadAtlas"

MAX_MESSAGE_CHARS = 4000
# Home Assistant's limit for an entity state.
MAX_STATE_CHARS = 255
NO_MESSAGE = "No message from Atlas yet"
