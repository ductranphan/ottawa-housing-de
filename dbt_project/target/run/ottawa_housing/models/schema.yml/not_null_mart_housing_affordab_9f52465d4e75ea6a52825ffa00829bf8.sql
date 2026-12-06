
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    



select annual_median_after_tax_income
from "ottawa_housing"."main"."mart_housing_affordability"
where annual_median_after_tax_income is null



  
  
      
    ) dbt_internal_test