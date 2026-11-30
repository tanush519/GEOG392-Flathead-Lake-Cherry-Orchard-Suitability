from pathlib import Path
import rasterio

# Locate the PRISM annual precipitation dataset
raster_path = (
    Path(__file__).resolve().parent / "data" / "prism_ppt_us_30s_2020_avg_30y" / "prism_ppt_us_30s_2020_avg_30y.tif"
)

# Open the raster and inspect its properties
with rasterio.open(raster_path) as src:
    print("Coordinate system:", src.crs)
    print("Raster width:", src.width)
    print("Raster height:", src.height)
    print("Number of bands:", src.count)
    print("NoData value:", src.nodata)
    print("Geographic bounds:", src.bounds)


# Test precipitation at a location near Flathead Lake
latitude = 47.90
longitude = -114.10

with rasterio.open(raster_path) as src:
    precipitation = next(src.sample([(longitude, latitude)]))[0]

    if precipitation == src.nodata:
        print("No precipitation data at this location.")
    else:
        print("Annual precipitation:", precipitation, "mm")

# Locate the PRISM annual minimum temperature dataset
temperature_path = (
    Path(__file__).resolve().parent / "data" / "prism_tmin_us_30s_2020_avg_30y" / "prism_tmin_us_30s_2020_avg_30y.tif"
)

# Open the temperature raster and inspect its properties
with rasterio.open(temperature_path) as src:
    print("\nTemperature raster:")
    print("Coordinate system:", src.crs)
    print("Raster width:", src.width)
    print("Raster height:", src.height)
    print("Number of bands:", src.count)
    print("NoData value:", src.nodata)
    print("Geographic bounds:", src.bounds)

# Test annual minimum temperature near Flathead Lake
with rasterio.open(temperature_path) as src:
    temperature = next(src.sample([(longitude, latitude)]))[0]

    if temperature == src.nodata:
        print("No temperature data at this location.")
    else:
        print("Annual mean of daily minimum temperature:", temperature, "°C")
