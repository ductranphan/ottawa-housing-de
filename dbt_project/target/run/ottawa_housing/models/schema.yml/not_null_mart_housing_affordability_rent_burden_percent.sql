
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select rent_burden_percent
from "ottawa_housing"."main"."mart_housing_affordability"
where rent_burden_percent is null



  
  
      
    ) dbt_internal_test