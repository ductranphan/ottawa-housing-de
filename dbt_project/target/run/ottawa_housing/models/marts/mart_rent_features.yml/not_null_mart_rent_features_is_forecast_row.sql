
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select is_forecast_row
from "ottawa_housing"."main"."mart_rent_features"
where is_forecast_row is null



  
  
      
    ) dbt_internal_test