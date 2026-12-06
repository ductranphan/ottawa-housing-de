
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select annual_average_cpi
from "ottawa_housing"."main"."int_annual_cpi"
where annual_average_cpi is null



  
  
      
    ) dbt_internal_test