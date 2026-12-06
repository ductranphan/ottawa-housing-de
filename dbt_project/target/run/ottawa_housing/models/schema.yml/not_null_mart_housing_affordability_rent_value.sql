
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select rent_value
from "ottawa_housing"."main"."mart_housing_affordability"
where rent_value is null



  
  
      
    ) dbt_internal_test