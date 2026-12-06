
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

with all_values as (

    select
        source as value_field,
        count(*) as n_records

    from "ottawa_housing"."main"."stg_cmhc_rents"
    group by source

)

select *
from all_values
where value_field not in (
    'cmhc'
)



  
  
      
    ) dbt_internal_test