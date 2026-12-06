
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select structure_type
from "ottawa_housing"."main"."mart_rent_features"
where structure_type is null



  
  
      
    ) dbt_internal_test