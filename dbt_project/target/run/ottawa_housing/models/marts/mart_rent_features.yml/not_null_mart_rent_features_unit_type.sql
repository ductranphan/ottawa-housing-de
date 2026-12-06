
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select unit_type
from "ottawa_housing"."main"."mart_rent_features"
where unit_type is null



  
  
      
    ) dbt_internal_test