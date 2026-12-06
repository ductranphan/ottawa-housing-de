
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select income_value
from "ottawa_housing"."main"."stg_income"
where income_value is null



  
  
      
    ) dbt_internal_test