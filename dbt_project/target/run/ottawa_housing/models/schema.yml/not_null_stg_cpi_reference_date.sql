
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select reference_date
from "ottawa_housing"."main"."stg_cpi"
where reference_date is null



  
  
      
    ) dbt_internal_test