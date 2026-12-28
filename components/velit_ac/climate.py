import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import climate
from esphome.const import CONF_ID
from . import VelitAC, CONF_VELIT_AC_ID, velit_ac_ns

CONF_SUPPORTS_HEAT = "supports_heat"
CONF_SUPPORTS_DRY = "supports_dry"

VelitACClimate = velit_ac_ns.class_("VelitACClimate", climate.Climate, cg.Component)

CONFIG_SCHEMA = climate.climate_schema(VelitACClimate).extend(
    {
        cv.GenerateID(CONF_VELIT_AC_ID): cv.use_id(VelitAC),
        # The 3000R has neither: it answers Heat with Fan, and Dry is not offered
        # by the Velit app. For other models.
        cv.Optional(CONF_SUPPORTS_HEAT, default=False): cv.boolean,
        cv.Optional(CONF_SUPPORTS_DRY, default=False): cv.boolean,
    }
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await climate.register_climate(var, config)
    cg.add(var.set_supports_heat(config[CONF_SUPPORTS_HEAT]))
    cg.add(var.set_supports_dry(config[CONF_SUPPORTS_DRY]))

    parent = await cg.get_variable(config[CONF_VELIT_AC_ID])
    cg.add(parent.set_climate(var))
