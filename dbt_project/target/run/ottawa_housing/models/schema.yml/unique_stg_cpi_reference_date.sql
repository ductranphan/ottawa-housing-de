
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  
    
    

select
    reference_date as unique_field,
    count(*) as n_records

from "ottawa_housing"."main"."stg_cpi"
where reference_date is not null
group by reference_date
having count(*) > 1



  
  
      
    ) dbt_internal_test