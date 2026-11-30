import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import ble_client
from esphome.const import CONF_ID

CODEOWNERS = ["@dwestcott"]
DEPENDENCIES = ["ble_client"]
AUTO_LOAD = ["sensor", "switch", "button", "binary_sensor", "climate", "text_sensor"]
MULTI_CONF = True

CONF_VELIT_HEATER_ID = "velit_heater_id"
CONF_IDLE_INTERVAL = "idle_interval"
CONF_MAX_FAILED_STARTS = "max_failed_starts"
CONF_START_LOCKOUT = "start_lockout"

velit_heater_ns = cg.esphome_ns.namespace("velit_heater")
VelitHeater = velit_heater_ns.class_(
    "VelitHeater", cg.PollingComponent, ble_client.BLEClientNode
)

CONFIG_SCHEMA = (
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(VelitHeater),
            # Poll rate in settled states (Standby / Normal / Overtemp Standby);
            # update_interval applies during transitions and after commands.
            cv.Optional(
                CONF_IDLE_INTERVAL, default="15s"
            ): cv.positive_time_period_milliseconds,
            # Start guard: after this many starts in a row that never lit
            # (judged from the casing temperature), startup() is refused for
            # start_lockout. 0 disables the guard.
            cv.Optional(CONF_MAX_FAILED_STARTS, default=2): cv.int_range(min=0, max=10),
            cv.Optional(
                CONF_START_LOCKOUT, default="60min"
            ): cv.positive_time_period_milliseconds,
        }
    )
    .extend(cv.polling_component_schema("5s"))
    .extend(ble_client.BLE_CLIENT_SCHEMA)
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await ble_client.register_ble_node(var, config)
    cg.add(var.set_idle_interval(config[CONF_IDLE_INTERVAL]))
    cg.add(var.set_max_failed_starts(config[CONF_MAX_FAILED_STARTS]))
    cg.add(var.set_start_lockout(config[CONF_START_LOCKOUT]))
