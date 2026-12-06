
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  select
    geography,
    structure_type,
    unit_type,
    count(*) as forecast_row_count
from "ottawa_housing"."main"."mart_rent_features"
where is_forecast_row
group by
    geography,
    structure_type,
    unit_type
having count(*) <> 1
  
  
      
    ) dbt_internal_test