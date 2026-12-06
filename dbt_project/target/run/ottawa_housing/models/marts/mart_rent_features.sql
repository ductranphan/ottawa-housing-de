
    

    create  table
      "ottawa_housing"."main"."mart_rent_features__dbt_tmp"
  
    
    as (
      with ordered as (

    select
        *,
        lag(reference_year) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as previous_year,

        lag(reference_year, 2) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as two_years_ago,

        lag(rent_growth_percent) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as previous_rent_growth,

        lag(rent_growth_percent, 2) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as two_year_rent_growth,

        lag(cpi_growth_percent) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as previous_cpi_growth,

        lag(annual_median_after_tax_income) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as previous_income,

        lag(rent_burden_percent) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as previous_rent_burden,

        lead(reference_year) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as next_year,

        lead(rent_growth_percent) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as next_rent_growth,

        max(reference_year) over (
            partition by geography, structure_type, unit_type
        ) as latest_year

    from "ottawa_housing"."main"."mart_housing_affordability"

),

derived as (

    select
        *,
        previous_year = reference_year - 1
            as previous_year_is_consecutive,

        two_years_ago = reference_year - 2
            as two_year_history_is_consecutive,

        next_year = reference_year + 1
            as year_gap_ok,

        case
            when previous_year = reference_year - 1
             and previous_income is not null
             and previous_income <> 0
            then 100.0
                * (annual_median_after_tax_income - previous_income)
                / previous_income
        end as income_growth_percent,

        case
            when next_year = reference_year + 1
            then next_rent_growth
        end as target_rent_growth_next

    from ordered

),

featured as (

    select
        *,
        lag(income_growth_percent) over (
            partition by geography, structure_type, unit_type
            order by reference_year
        ) as previous_income_growth

    from derived

)

select
    reference_year,
    geography,
    structure_type,
    unit_type,

    rent_value,
    rent_growth_percent,
    cpi_growth_percent,
    annual_median_after_tax_income,
    income_growth_percent,
    rent_burden_percent,

    case
        when previous_year_is_consecutive
        then previous_rent_growth
    end as rent_growth_lag1,

    case
        when previous_year_is_consecutive
         and two_year_history_is_consecutive
        then two_year_rent_growth
    end as rent_growth_lag2,

    case
        when previous_year_is_consecutive
        then previous_cpi_growth
    end as cpi_growth_lag1,

    case
        when previous_year_is_consecutive
        then previous_income_growth
    end as income_growth_lag1,

    case
        when previous_year_is_consecutive
        then previous_rent_burden
    end as rent_burden_lag1,

    case
        when previous_year_is_consecutive
         and two_year_history_is_consecutive
        then (
            rent_growth_percent
            + previous_rent_growth
            + two_year_rent_growth
        ) / 3.0
    end as rent_growth_roll3_mean,

    rent_growth_percent - cpi_growth_percent
        as rent_vs_cpi_gap,

    target_rent_growth_next,
    year_gap_ok,

    target_rent_growth_next is null
        and reference_year = latest_year
        as is_forecast_row

from featured
    );
    
  