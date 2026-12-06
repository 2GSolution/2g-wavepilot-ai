# Separate GPL-2.0-or-later receiver process; communicates with the app over TCP.
FROM debian:bookworm-slim AS build
ARG RTLSDR_COMMIT=67d4a4ed54e964be128a69c05bf95625a16c52d2
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates git cmake build-essential pkg-config libusb-1.0-0-dev && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/rtlsdrblog/rtl-sdr-blog.git /src && cd /src && git checkout "$RTLSDR_COMMIT" && cmake -S . -B build -DDETACH_KERNEL_DRIVER=ON -DINSTALL_UDEV_RULES=OFF && cmake --build build -j2 && cmake --install build
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends libusb-1.0-0 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=build /usr/local/ /usr/local/
RUN ldconfig
EXPOSE 1234
ENTRYPOINT ["rtl_tcp", "-a", "0.0.0.0", "-p", "1234"]
