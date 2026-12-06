
    
    

select
    reference_year as unique_field,
    count(*) as n_records

from "ottawa_housing"."main"."int_annual_cpi"
where reference_year is not null
group by reference_year
having count(*) > 1


