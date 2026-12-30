#pragma once
#include "grid.h"
#include <cstring>
#include <dlfcn.h>

static std::string runVulkan(void *lib, bool custom) {
  auto get = (PFN_vkGetInstanceProcAddr)dlsym(lib, "vkGetInstanceProcAddr");
  if (!get)
    return "No vkGetInstanceProcAddr";
  auto create = (PFN_vkCreateInstance)get(nullptr, "vkCreateInstance");
  if (!create)
    return "No vkCreateInstance";
  VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
  app.pApplicationName = "Larnneire";
  app.apiVersion = VK_API_VERSION_1_1;
  VkInstanceCreateInfo info{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
  info.pApplicationInfo = &app;
  VkInstance instance;
  VkResult rc = create(&info, nullptr, &instance);
  if (rc != VK_SUCCESS)
    return "vkCreateInstance (1.1) result " + std::to_string(rc);
#define LOAD(fn) auto fn = (PFN_##fn)get(instance, #fn)
  LOAD(vkDestroyInstance);
  LOAD(vkEnumeratePhysicalDevices);
  LOAD(vkGetPhysicalDeviceProperties2);
  LOAD(vkEnumerateDeviceExtensionProperties);
  if (!vkDestroyInstance || !vkEnumeratePhysicalDevices ||
      !vkGetPhysicalDeviceProperties2 || !vkEnumerateDeviceExtensionProperties)
    return "Missing Vulkan 1.1 entry points";
  std::ostringstream out;
  uint32_t n = 0;
  rc = vkEnumeratePhysicalDevices(instance, &n, nullptr);
  std::vector<VkPhysicalDevice> devices(n);
  if (rc == VK_SUCCESS && n)
    rc = vkEnumeratePhysicalDevices(instance, &n, devices.data());
  out << "enumerate=" << rc << " count=" << n;
  if (rc == VK_SUCCESS)
    for (uint32_t i = 0; i < n; i++) {
      auto dev = devices[i];
      VkPhysicalDeviceProperties2 p{
          VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2};
      vkGetPhysicalDeviceProperties2(dev, &p);
      auto &v = p.properties;
      out << "\n"
          << v.deviceName << " vendor=" << v.vendorID
          << " device=" << v.deviceID << " driverVersion=" << v.driverVersion
          << " API " << VK_VERSION_MAJOR(v.apiVersion) << "."
          << VK_VERSION_MINOR(v.apiVersion) << "."
          << VK_VERSION_PATCH(v.apiVersion);
      uint32_t k = 0;
      rc = vkEnumerateDeviceExtensionProperties(dev, nullptr, &k, nullptr);
      std::vector<VkExtensionProperties> ext(k);
      if (rc == VK_SUCCESS && k)
        rc = vkEnumerateDeviceExtensionProperties(dev, nullptr, &k, ext.data());
      if (rc != VK_SUCCESS) {
        out << " extension query failed " << rc;
        continue;
      }
      bool driver = v.apiVersion >= VK_API_VERSION_1_2, swap = false;
      for (uint32_t j = 0; j < k; j++) {
        const char *x = ext[j].extensionName;
        driver |= !strcmp(x, "VK_KHR_driver_properties");
        swap |= !strcmp(x, "VK_KHR_swapchain");
#ifdef __ANDROID__
        __android_log_print(ANDROID_LOG_INFO, "Larnneire",
                            "device extension %s", x);
#endif
      }
      out << " extensions=" << k << " swapchain=" << (swap ? "yes" : "no");
      bool turnip = false;
      if (!swap)
        out << " missing VK_KHR_swapchain";
      if (driver) {
        VkPhysicalDeviceDriverProperties props{
            VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
        p.pNext = &props;
        vkGetPhysicalDeviceProperties2(dev, &p);
        out << "\n"
            << props.driverName << " " << props.driverInfo
            << " id=" << props.driverID;
        turnip = props.driverID == VK_DRIVER_ID_MESA_TURNIP;
      } else
        out << " driver identity unavailable";
      if (custom && !turnip) {
        out << "\nFAIL Turnip not confirmed. Custom draw skipped.";
        continue;
      }
      out << (custom ? "\nTurnip confirmed" : "\nSystem") << " offscreen";
      if (v.apiVersion < VK_API_VERSION_1_1)
        out << " requires Vulkan 1.1";
      else if (!grid::draw(get, instance, dev, out))
        return out.str();
    }
  vkDestroyInstance(instance, nullptr);
  return out.str();
}
#undef LOAD
