
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select rent_growth_percent
from "ottawa_housing"."main"."mart_rent_features"
where rent_growth_percent is null



  
  
      
    ) dbt_internal_test