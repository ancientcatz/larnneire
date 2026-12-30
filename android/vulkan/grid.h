#pragma once
#include <chrono>
#include <sstream>
#include <vector>
#include <vulkan/vulkan.h>

namespace grid {
constexpr uint32_t vertex[] =
#include "grid.vert.inc"
    ;
constexpr uint32_t fragment[] =
#include "grid.frag.inc"
    ;

// Returning false means work may still be in flight. Leave the instance to
// the disposable probe process, never destroy resources under a pending draw.
inline bool draw(PFN_vkGetInstanceProcAddr get, VkInstance instance,
                 VkPhysicalDevice gpu, std::ostringstream &out) {
  constexpr uint32_t side = 64, bytes = side * side * 4;
  constexpr VkFormat format = VK_FORMAT_R8G8B8A8_UNORM;
#define VK_FN(fn)                                                              \
  auto fn = reinterpret_cast<PFN_##fn>(get(instance, #fn));                    \
  if (!fn) {                                                                   \
    out << " missing " #fn;                                                    \
    return true;                                                               \
  }
  VK_FN(vkGetPhysicalDeviceQueueFamilyProperties)
  VK_FN(vkGetPhysicalDeviceMemoryProperties)
  VK_FN(vkCreateDevice)
  VK_FN(vkDestroyDevice)
  VK_FN(vkGetDeviceQueue)
  VK_FN(vkCreateImage)
  VK_FN(vkDestroyImage)
  VK_FN(vkCreateBuffer)
  VK_FN(vkDestroyBuffer)
  VK_FN(vkGetImageMemoryRequirements)
  VK_FN(vkGetBufferMemoryRequirements)
  VK_FN(vkAllocateMemory)
  VK_FN(vkFreeMemory)
  VK_FN(vkBindImageMemory)
  VK_FN(vkBindBufferMemory)
  VK_FN(vkCreateImageView)
  VK_FN(vkDestroyImageView)
  VK_FN(vkCreateRenderPass)
  VK_FN(vkDestroyRenderPass)
  VK_FN(vkCreateFramebuffer)
  VK_FN(vkDestroyFramebuffer)
  VK_FN(vkCreateShaderModule)
  VK_FN(vkDestroyShaderModule)
  VK_FN(vkCreatePipelineLayout)
  VK_FN(vkDestroyPipelineLayout)
  VK_FN(vkCreateGraphicsPipelines)
  VK_FN(vkDestroyPipeline)
  VK_FN(vkCreateCommandPool)
  VK_FN(vkDestroyCommandPool)
  VK_FN(vkAllocateCommandBuffers)
  VK_FN(vkBeginCommandBuffer)
  VK_FN(vkCmdBeginRenderPass)
  VK_FN(vkCmdBindPipeline)
  VK_FN(vkCmdDraw)
  VK_FN(vkCmdEndRenderPass)
  VK_FN(vkCmdCopyImageToBuffer)
  VK_FN(vkCmdPipelineBarrier)
  VK_FN(vkEndCommandBuffer)
  VK_FN(vkCreateFence)
  VK_FN(vkDestroyFence)
  VK_FN(vkQueueSubmit)
  VK_FN(vkWaitForFences)
  VK_FN(vkMapMemory)
  VK_FN(vkUnmapMemory)
#undef VK_FN
  uint32_t count = 0;
  vkGetPhysicalDeviceQueueFamilyProperties(gpu, &count, nullptr);
  std::vector<VkQueueFamilyProperties> families(count);
  vkGetPhysicalDeviceQueueFamilyProperties(gpu, &count, families.data());
  uint32_t family = 0;
  while (family < count &&
         !(families[family].queueFlags & VK_QUEUE_GRAPHICS_BIT))
    ++family;
  if (family == count) {
    out << " no graphics queue";
    return true;
  }
  out << " queue=" << family;
  float priority = 1;
  VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
  qi.queueFamilyIndex = family;
  qi.queueCount = 1;
  qi.pQueuePriorities = &priority;
  VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
  di.queueCreateInfoCount = 1;
  di.pQueueCreateInfos = &qi;
  VkDevice d{};
  VkImage image{};
  VkBuffer buffer{};
  VkDeviceMemory im{}, bm{};
  VkImageView view{};
  VkRenderPass pass{};
  VkFramebuffer frame{};
  VkShaderModule shaders[2]{};
  VkPipelineLayout layout{};
  VkPipeline pipeline{};
  VkCommandPool pool{};
  VkFence fence{};
  auto cleanup = [&] {
    if (!d)
      return;
    vkDestroyFence(d, fence, nullptr);
    vkDestroyCommandPool(d, pool, nullptr);
    vkDestroyPipeline(d, pipeline, nullptr);
    vkDestroyPipelineLayout(d, layout, nullptr);
    for (auto s : shaders)
      vkDestroyShaderModule(d, s, nullptr);
    vkDestroyFramebuffer(d, frame, nullptr);
    vkDestroyRenderPass(d, pass, nullptr);
    vkDestroyImageView(d, view, nullptr);
    vkDestroyImage(d, image, nullptr);
    vkDestroyBuffer(d, buffer, nullptr);
    vkFreeMemory(d, im, nullptr);
    vkFreeMemory(d, bm, nullptr);
    vkDestroyDevice(d, nullptr);
  };
#define CHECK(fn, ...)                                                         \
  do {                                                                         \
    VkResult r = fn(__VA_ARGS__);                                              \
    if (r != VK_SUCCESS) {                                                     \
      out << " FAIL " #fn "=" << r;                                            \
      return true;                                                             \
    }                                                                          \
  } while (0)
  auto render = [&] {
    CHECK(vkCreateDevice, gpu, &di, nullptr, &d);
    VkQueue queue;
    vkGetDeviceQueue(d, family, 0, &queue);
    VkImageCreateInfo ii{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
    ii.imageType = VK_IMAGE_TYPE_2D;
    ii.format = format;
    ii.extent = {side, side, 1};
    ii.mipLevels = ii.arrayLayers = 1;
    ii.samples = VK_SAMPLE_COUNT_1_BIT;
    ii.usage =
        VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT;
    CHECK(vkCreateImage, d, &ii, nullptr, &image);
    VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bi.size = bytes;
    bi.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    CHECK(vkCreateBuffer, d, &bi, nullptr, &buffer);
    VkPhysicalDeviceMemoryProperties mem;
    vkGetPhysicalDeviceMemoryProperties(gpu, &mem);
    auto allocate = [&](VkMemoryRequirements req, VkMemoryPropertyFlags flags,
                        VkDeviceMemory *dst) {
      for (uint32_t i = 0; i < mem.memoryTypeCount; ++i) {
        if ((req.memoryTypeBits & (1u << i)) &&
            (mem.memoryTypes[i].propertyFlags & flags) == flags) {
          VkMemoryAllocateInfo ai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
          ai.memoryTypeIndex = i;
          ai.allocationSize = req.size;
          return vkAllocateMemory(d, &ai, nullptr, dst);
        }
      }
      return VK_ERROR_FEATURE_NOT_PRESENT;
    };
    VkMemoryRequirements req;
    vkGetImageMemoryRequirements(d, image, &req);
    CHECK(allocate, req, 0, &im);
    CHECK(vkBindImageMemory, d, image, im, 0);
    vkGetBufferMemoryRequirements(d, buffer, &req);
    CHECK(allocate, req,
          VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
              VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,
          &bm);
    CHECK(vkBindBufferMemory, d, buffer, bm, 0);
    VkImageViewCreateInfo vi{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
    vi.image = image;
    vi.viewType = VK_IMAGE_VIEW_TYPE_2D;
    vi.format = format;
    vi.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
    CHECK(vkCreateImageView, d, &vi, nullptr, &view);
    VkAttachmentDescription color{};
    color.format = format;
    color.samples = VK_SAMPLE_COUNT_1_BIT;
    color.loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR;
    color.storeOp = VK_ATTACHMENT_STORE_OP_STORE;
    color.finalLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
    VkAttachmentReference ref{0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkSubpassDescription sub{};
    sub.colorAttachmentCount = 1;
    sub.pColorAttachments = &ref;
    VkSubpassDependency dep{0,
                            VK_SUBPASS_EXTERNAL,
                            VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
                            VK_PIPELINE_STAGE_TRANSFER_BIT,
                            VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,
                            VK_ACCESS_TRANSFER_READ_BIT,
                            0};
    VkRenderPassCreateInfo rp{VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO};
    rp.attachmentCount = rp.subpassCount = rp.dependencyCount = 1;
    rp.pAttachments = &color;
    rp.pSubpasses = &sub;
    rp.pDependencies = &dep;
    CHECK(vkCreateRenderPass, d, &rp, nullptr, &pass);
    VkFramebufferCreateInfo fi{VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO};
    fi.renderPass = pass;
    fi.attachmentCount = 1;
    fi.pAttachments = &view;
    fi.width = fi.height = side;
    fi.layers = 1;
    CHECK(vkCreateFramebuffer, d, &fi, nullptr, &frame);
    VkPipelineShaderStageCreateInfo stages[2]{};
    for (int i = 0; i < 2; ++i) {
      VkShaderModuleCreateInfo si{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
      si.pCode = i ? fragment : vertex;
      si.codeSize = i ? sizeof(fragment) : sizeof(vertex);
      CHECK(vkCreateShaderModule, d, &si, nullptr, &shaders[i]);
      stages[i].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
      stages[i].stage =
          i ? VK_SHADER_STAGE_FRAGMENT_BIT : VK_SHADER_STAGE_VERTEX_BIT;
      stages[i].module = shaders[i];
      stages[i].pName = "main";
    }
    VkPipelineLayoutCreateInfo li{
        VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    CHECK(vkCreatePipelineLayout, d, &li, nullptr, &layout);
    VkPipelineVertexInputStateCreateInfo input{
        VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    VkPipelineInputAssemblyStateCreateInfo assembly{
        VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO};
    assembly.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
    VkViewport viewport{0, 0, side, side, 0, 1};
    VkRect2D area{{0, 0}, {side, side}};
    VkPipelineViewportStateCreateInfo vp{
        VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO};
    vp.viewportCount = vp.scissorCount = 1;
    vp.pViewports = &viewport;
    vp.pScissors = &area;
    VkPipelineRasterizationStateCreateInfo raster{
        VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO};
    raster.lineWidth = 1;
    VkPipelineMultisampleStateCreateInfo ms{
        VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO};
    ms.rasterizationSamples = VK_SAMPLE_COUNT_1_BIT;
    VkPipelineColorBlendAttachmentState rgba{};
    rgba.colorWriteMask = 15;
    VkPipelineColorBlendStateCreateInfo blend{
        VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO};
    blend.attachmentCount = 1;
    blend.pAttachments = &rgba;
    VkGraphicsPipelineCreateInfo pi{
        VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO};
    pi.layout = layout;
    pi.renderPass = pass;
    pi.stageCount = 2;
    pi.pStages = stages;
    pi.pVertexInputState = &input;
    pi.pInputAssemblyState = &assembly;
    pi.pViewportState = &vp;
    pi.pRasterizationState = &raster;
    pi.pMultisampleState = &ms;
    pi.pColorBlendState = &blend;
    auto before = std::chrono::steady_clock::now();
    CHECK(vkCreateGraphicsPipelines, d, VK_NULL_HANDLE, 1, &pi, nullptr,
          &pipeline);
    out << " pipeline_us="
        << std::chrono::duration_cast<std::chrono::microseconds>(
               std::chrono::steady_clock::now() - before)
               .count();
    VkCommandPoolCreateInfo ci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    ci.queueFamilyIndex = family;
    CHECK(vkCreateCommandPool, d, &ci, nullptr, &pool);
    VkCommandBufferAllocateInfo ai{
        VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    ai.commandPool = pool;
    ai.commandBufferCount = 1;
    VkCommandBuffer cmd;
    CHECK(vkAllocateCommandBuffers, d, &ai, &cmd);
    VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    CHECK(vkBeginCommandBuffer, cmd, &begin);
    VkClearValue clear{};
    VkRenderPassBeginInfo start{VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO};
    start.renderPass = pass;
    start.framebuffer = frame;
    start.renderArea = area;
    start.clearValueCount = 1;
    start.pClearValues = &clear;
    vkCmdBeginRenderPass(cmd, &start, VK_SUBPASS_CONTENTS_INLINE);
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_GRAPHICS, pipeline);
    vkCmdDraw(cmd, 3, 1, 0, 0);
    vkCmdEndRenderPass(cmd);
    VkBufferImageCopy copy{};
    copy.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1};
    copy.imageExtent = ii.extent;
    vkCmdCopyImageToBuffer(cmd, image, color.finalLayout, buffer, 1, &copy);
    VkMemoryBarrier barrier{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    barrier.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
    barrier.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT,
                         VK_PIPELINE_STAGE_HOST_BIT, 0, 1, &barrier, 0, nullptr,
                         0, nullptr);
    CHECK(vkEndCommandBuffer, cmd);
    VkFenceCreateInfo f{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    CHECK(vkCreateFence, d, &f, nullptr, &fence);
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount = 1;
    submit.pCommandBuffers = &cmd;
    CHECK(vkQueueSubmit, queue, 1, &submit, fence);
    VkResult wait = vkWaitForFences(d, 1, &fence, VK_TRUE, 5000000000ULL);
    if (wait != VK_SUCCESS) {
      out << " FAIL vkWaitForFences=" << wait;
      return false;
    }
    void *mapped;
    CHECK(vkMapMemory, d, bm, 0, bytes, 0, &mapped);
    unsigned errors = 0;
    for (unsigned y = 0; y < side; ++y)
      for (unsigned x = 0; x < side; ++x) {
        auto pixel =
            static_cast<const unsigned char *>(mapped) + 4 * (y * side + x);
        errors += pixel[0] != (x >= 32 ? 255 : 0) ||
                  pixel[1] != (y >= 32 ? 255 : 0) ||
                  pixel[2] != (((x ^ y) & 4) ? 255 : 0) || pixel[3] != 255;
      }
    vkUnmapMemory(d, bm);
    out << " grid=" << (errors ? "FAIL" : "PASS") << " mismatches=" << errors
        << "/4096";
    return true;
  };
#undef CHECK
  if (!render())
    return false;
  cleanup();
  return true;
}
} // namespace grid
