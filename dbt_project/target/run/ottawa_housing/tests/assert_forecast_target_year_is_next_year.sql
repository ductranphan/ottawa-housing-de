
    
    select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
  with checked as (

    select
        *,
        lead(reference_year) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as expected_target_year,

        lead(rent_growth_percent) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as expected_target_growth

    from "ottawa_housing"."main"."mart_rent_features"

)

select *
from checked
where target_rent_growth_next is not null
  and (
      expected_target_year <> reference_year + 1
      or target_rent_growth_next is distinct from expected_target_growth
  )
  
  
      
    ) dbt_internal_test