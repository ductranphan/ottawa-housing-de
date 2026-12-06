
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select cpi_value
from "ottawa_housing"."main"."stg_cpi"
where cpi_value is null



  
  
      
    ) dbt_internal_test