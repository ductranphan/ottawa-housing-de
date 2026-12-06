
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select reference_year
from "ottawa_housing"."main"."int_annual_cpi"
where reference_year is null



  
  
      
    ) dbt_internal_test