
    
    

with all_values as (

    select
        source as value_field,
        count(*) as n_records

    from "ottawa_housing"."main"."stg_income"
    group by source

)

select *
from all_values
where value_field not in (
    'statcan'
)


