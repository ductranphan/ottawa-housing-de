select *
from "ottawa_housing"."main"."mart_rent_features"
where is_forecast_row = false
  and (
      reference_year is null
      or geography is null
      or structure_type is null
      or unit_type is null
      or rent_growth_percent is null
  )