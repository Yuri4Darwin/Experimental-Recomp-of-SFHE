#include "quad.h"
#include <stddef.h>
#include <string.h>
#include <vulkan/vulkan.h>
#include "vert.h"
#include "frag.h"

_Static_assert(sizeof(AirVertex)==32 && sizeof(AirParams)==96,"Unexpected batch layout");
#define CHECK(call) do { VkResult r_=(call); if(r_!=VK_SUCCESS){rc=r_<0?r_:-1;goto done;} } while(0)
#define INFO(type) .sType=VK_STRUCTURE_TYPE_##type
typedef struct { VkImage image; VkDeviceMemory memory; VkImageView view; } Image;

static uint32_t memory_type(VkPhysicalDevice gpu,uint32_t bits,VkMemoryPropertyFlags flags){
    VkPhysicalDeviceMemoryProperties props;
    vkGetPhysicalDeviceMemoryProperties(gpu,&props);
    for(uint32_t i=0;i<props.memoryTypeCount;i++)
        if((bits&(1u<<i)) && (props.memoryTypes[i].propertyFlags&flags)==flags)return i;
    return UINT32_MAX;
}

static int make_image(VkPhysicalDevice gpu,VkDevice dev,Image *dst,uint32_t w,uint32_t h,VkImageUsageFlags usage){
    int rc=-1;
    VkImageCreateInfo ci={INFO(IMAGE_CREATE_INFO),.imageType=VK_IMAGE_TYPE_2D,
        .format=VK_FORMAT_R8G8B8A8_UNORM,.extent={w,h,1},.mipLevels=1,.arrayLayers=1,
        .samples=VK_SAMPLE_COUNT_1_BIT,.usage=usage};
    CHECK(vkCreateImage(dev,&ci,NULL,&dst->image));
    VkMemoryRequirements req;
    vkGetImageMemoryRequirements(dev,dst->image,&req);
    uint32_t type=memory_type(gpu,req.memoryTypeBits,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
    if(type==UINT32_MAX)goto done;
    VkMemoryAllocateInfo alloc={INFO(MEMORY_ALLOCATE_INFO),.allocationSize=req.size,.memoryTypeIndex=type};
    CHECK(vkAllocateMemory(dev,&alloc,NULL,&dst->memory));
    CHECK(vkBindImageMemory(dev,dst->image,dst->memory,0));
    VkImageViewCreateInfo view={INFO(IMAGE_VIEW_CREATE_INFO),.image=dst->image,.viewType=VK_IMAGE_VIEW_TYPE_2D,
        .format=ci.format,.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1}};
    CHECK(vkCreateImageView(dev,&view,NULL,&dst->view));
    rc=0;
done:
    return rc;
}

int sfhe_vk_render(const AirVertex *vertices,uint32_t nv,const uint16_t *indices,uint32_t ni,
                   const AirParams *p,const uint8_t *texture,uint32_t tw,uint32_t th,
                   uint8_t *out,uint32_t w,uint32_t h){
    if(!vertices || !indices || !p || !texture || !out || !nv || nv>65536 || !ni ||
       ni%3 || ni>1048576 || p->mode>2 || !w || !h || !tw || !th ||
       w>4096 || h>4096 || tw>4096 || th>4096)return -1;
    for(uint32_t i=0;i<ni;i++)if(indices[i]>=nv)return -1;
    int rc=-1;
    VkInstance instance=0; VkDevice dev=0; VkPhysicalDevice gpu=0;
    VkBuffer buffer=0; VkDeviceMemory mem=0; void *mapped=NULL;
    VkRenderPass pass=0; VkFramebuffer fb=0; VkPipeline pipeline=0;
    VkPipelineLayout layout=0; VkShaderModule modules[2]={0};
    VkDescriptorSetLayout setLayout=0; VkDescriptorPool pool=0;
    VkSampler sampler=0; VkCommandPool commands=0;
    Image images[2]={0};
    VkInstanceCreateInfo ici={INFO(INSTANCE_CREATE_INFO)};
#ifdef __APPLE__
    const char *portability=VK_KHR_PORTABILITY_ENUMERATION_EXTENSION_NAME;
    ici.enabledExtensionCount=1;ici.ppEnabledExtensionNames=&portability;
    ici.flags=VK_INSTANCE_CREATE_ENUMERATE_PORTABILITY_BIT_KHR;
#endif
    CHECK(vkCreateInstance(&ici,NULL,&instance));
    VkPhysicalDevice devices[16];
    uint32_t count=16,family=0;
    CHECK(vkEnumeratePhysicalDevices(instance,&count,devices));
    for(uint32_t i=0;i<count && !gpu;i++){
        uint32_t n=32;
        VkQueueFamilyProperties queues[32];
        vkGetPhysicalDeviceQueueFamilyProperties(devices[i],&n,queues);
        for(uint32_t j=0;j<n;j++)if(queues[j].queueFlags&VK_QUEUE_GRAPHICS_BIT){
            gpu=devices[i];family=j;break;
        }
    }
    if(!gpu)goto done;
    float priority=1;
    VkDeviceQueueCreateInfo qci={INFO(DEVICE_QUEUE_CREATE_INFO),.queueFamilyIndex=family,.queueCount=1,.pQueuePriorities=&priority};
    VkDeviceCreateInfo dci={INFO(DEVICE_CREATE_INFO),.queueCreateInfoCount=1,.pQueueCreateInfos=&qci};
#ifdef __APPLE__
    const char *subset="VK_KHR_portability_subset";
    dci.enabledExtensionCount=1;dci.ppEnabledExtensionNames=&subset;
#endif
    CHECK(vkCreateDevice(gpu,&dci,NULL,&dev));
    VkQueue queue;
    vkGetDeviceQueue(dev,family,0,&queue);
    // One coherent buffer for geometry, upload and readback. The regions never overlap.
    VkDeviceSize indexAt=nv*sizeof(*vertices),texAt=(indexAt+ni*2+3)&~(VkDeviceSize)3;
    VkDeviceSize readAt=texAt+tw*th*4,size=readAt+w*h*4;
    VkBufferCreateInfo bci={INFO(BUFFER_CREATE_INFO),.size=size,.usage=VK_BUFFER_USAGE_VERTEX_BUFFER_BIT|
        VK_BUFFER_USAGE_INDEX_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    CHECK(vkCreateBuffer(dev,&bci,NULL,&buffer));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(dev,buffer,&req);
    uint32_t type=memory_type(gpu,req.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    if(type==UINT32_MAX)goto done;
    VkMemoryAllocateInfo alloc={INFO(MEMORY_ALLOCATE_INFO),.allocationSize=req.size,.memoryTypeIndex=type};
    CHECK(vkAllocateMemory(dev,&alloc,NULL,&mem));
    CHECK(vkBindBufferMemory(dev,buffer,mem,0));
    CHECK(vkMapMemory(dev,mem,0,size,0,&mapped));
    memcpy(mapped,vertices,indexAt);
    memcpy((uint8_t*)mapped+indexAt,indices,ni*2);
    memcpy((uint8_t*)mapped+texAt,texture,tw*th*4);
    if(make_image(gpu,dev,&images[0],w,h,VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT) ||
       make_image(gpu,dev,&images[1],tw,th,VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT))goto done;
    VkSamplerCreateInfo sci={INFO(SAMPLER_CREATE_INFO),.addressModeU=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,
        .addressModeV=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE};
    CHECK(vkCreateSampler(dev,&sci,NULL,&sampler));
    VkDescriptorSetLayoutBinding binding={0,VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER,1,VK_SHADER_STAGE_FRAGMENT_BIT,NULL};
    VkDescriptorSetLayoutCreateInfo slci={INFO(DESCRIPTOR_SET_LAYOUT_CREATE_INFO),.bindingCount=1,.pBindings=&binding};
    CHECK(vkCreateDescriptorSetLayout(dev,&slci,NULL,&setLayout));
    VkDescriptorPoolSize ps={binding.descriptorType,1};
    VkDescriptorPoolCreateInfo pci={INFO(DESCRIPTOR_POOL_CREATE_INFO),.maxSets=1,.poolSizeCount=1,.pPoolSizes=&ps};
    CHECK(vkCreateDescriptorPool(dev,&pci,NULL,&pool));
    VkDescriptorSetAllocateInfo sai={INFO(DESCRIPTOR_SET_ALLOCATE_INFO),.descriptorPool=pool,.descriptorSetCount=1,.pSetLayouts=&setLayout};
    VkDescriptorSet set;
    CHECK(vkAllocateDescriptorSets(dev,&sai,&set));
    VkDescriptorImageInfo image={sampler,images[1].view,VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL};
    VkWriteDescriptorSet write={INFO(WRITE_DESCRIPTOR_SET),.dstSet=set,.descriptorCount=1,.descriptorType=ps.type,.pImageInfo=&image};
    vkUpdateDescriptorSets(dev,1,&write,0,NULL);
    VkAttachmentDescription color={.format=VK_FORMAT_R8G8B8A8_UNORM,.samples=VK_SAMPLE_COUNT_1_BIT,
        .loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,
        .initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL};
    VkAttachmentReference ref={0,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkSubpassDescription subpass={.pipelineBindPoint=VK_PIPELINE_BIND_POINT_GRAPHICS,.colorAttachmentCount=1,.pColorAttachments=&ref};
    VkSubpassDependency dep={0,VK_SUBPASS_EXTERNAL,VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
        VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,VK_ACCESS_TRANSFER_READ_BIT,0};
    VkRenderPassCreateInfo rp={INFO(RENDER_PASS_CREATE_INFO),.attachmentCount=1,.pAttachments=&color,
        .subpassCount=1,.pSubpasses=&subpass,.dependencyCount=1,.pDependencies=&dep};
    CHECK(vkCreateRenderPass(dev,&rp,NULL,&pass));
    VkFramebufferCreateInfo fci={INFO(FRAMEBUFFER_CREATE_INFO),.renderPass=pass,.attachmentCount=1,
        .pAttachments=&images[0].view,.width=w,.height=h,.layers=1};
    CHECK(vkCreateFramebuffer(dev,&fci,NULL,&fb));
    VkPushConstantRange range={VK_SHADER_STAGE_VERTEX_BIT|VK_SHADER_STAGE_FRAGMENT_BIT,0,sizeof(*p)};
    VkPipelineLayoutCreateInfo lci={INFO(PIPELINE_LAYOUT_CREATE_INFO),.setLayoutCount=1,.pSetLayouts=&setLayout,
        .pushConstantRangeCount=1,.pPushConstantRanges=&range};
    CHECK(vkCreatePipelineLayout(dev,&lci,NULL,&layout));
    VkPipelineShaderStageCreateInfo stages[2];
    for(int i=0;i<2;i++){
        VkShaderModuleCreateInfo shader={INFO(SHADER_MODULE_CREATE_INFO),
            .codeSize=i?sizeof(quad_frag):sizeof(quad_vert),.pCode=i?quad_frag:quad_vert};
        CHECK(vkCreateShaderModule(dev,&shader,NULL,&modules[i]));
        stages[i]=(VkPipelineShaderStageCreateInfo){INFO(PIPELINE_SHADER_STAGE_CREATE_INFO),
            .stage=i?VK_SHADER_STAGE_FRAGMENT_BIT:VK_SHADER_STAGE_VERTEX_BIT,.module=modules[i],.pName="main"};
    }
    VkVertexInputBindingDescription vertex={0,sizeof(AirVertex),VK_VERTEX_INPUT_RATE_VERTEX};
    VkVertexInputAttributeDescription attributes[]={
        {0,0,VK_FORMAT_R32G32_SFLOAT,offsetof(AirVertex,xy)},
        {1,0,VK_FORMAT_R32G32B32A32_SFLOAT,offsetof(AirVertex,rgba)},
        {2,0,VK_FORMAT_R32G32_SFLOAT,offsetof(AirVertex,uv)}};
    VkPipelineVertexInputStateCreateInfo vi={INFO(PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO),
        .vertexBindingDescriptionCount=1,.pVertexBindingDescriptions=&vertex,
        .vertexAttributeDescriptionCount=3,.pVertexAttributeDescriptions=attributes};
    VkPipelineInputAssemblyStateCreateInfo ia={INFO(PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO),.topology=VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
    VkViewport viewport={0,0,w,h,0,1};
    VkRect2D rect={{0,0},{w,h}};
    VkPipelineViewportStateCreateInfo vp={INFO(PIPELINE_VIEWPORT_STATE_CREATE_INFO),
        .viewportCount=1,.pViewports=&viewport,.scissorCount=1,.pScissors=&rect};
    VkPipelineRasterizationStateCreateInfo raster={INFO(PIPELINE_RASTERIZATION_STATE_CREATE_INFO),.lineWidth=1};
    VkPipelineMultisampleStateCreateInfo ms={INFO(PIPELINE_MULTISAMPLE_STATE_CREATE_INFO),.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT};
    VkPipelineColorBlendAttachmentState blend={.blendEnable=!p->opaque,.srcColorBlendFactor=VK_BLEND_FACTOR_ONE,
        .dstColorBlendFactor=VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA,.srcAlphaBlendFactor=VK_BLEND_FACTOR_ONE,
        .dstAlphaBlendFactor=VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA,.colorWriteMask=15};
    VkPipelineColorBlendStateCreateInfo bs={INFO(PIPELINE_COLOR_BLEND_STATE_CREATE_INFO),.attachmentCount=1,.pAttachments=&blend};
    VkGraphicsPipelineCreateInfo gp={INFO(GRAPHICS_PIPELINE_CREATE_INFO),.stageCount=2,.pStages=stages,
        .pVertexInputState=&vi,.pInputAssemblyState=&ia,.pViewportState=&vp,.pRasterizationState=&raster,
        .pMultisampleState=&ms,.pColorBlendState=&bs,.layout=layout,.renderPass=pass};
    CHECK(vkCreateGraphicsPipelines(dev,VK_NULL_HANDLE,1,&gp,NULL,&pipeline));
    VkCommandPoolCreateInfo cpi={INFO(COMMAND_POOL_CREATE_INFO),.queueFamilyIndex=family};
    CHECK(vkCreateCommandPool(dev,&cpi,NULL,&commands));
    VkCommandBufferAllocateInfo cai={INFO(COMMAND_BUFFER_ALLOCATE_INFO),.commandPool=commands,.commandBufferCount=1};
    VkCommandBuffer cmd;
    CHECK(vkAllocateCommandBuffers(dev,&cai,&cmd));
    VkCommandBufferBeginInfo begin={INFO(COMMAND_BUFFER_BEGIN_INFO),.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    CHECK(vkBeginCommandBuffer(cmd,&begin));
    VkImageMemoryBarrier barrier={INFO(IMAGE_MEMORY_BARRIER),.image=images[1].image,
        .srcQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED,
        .subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1},
        .newLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT};
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,NULL,0,NULL,1,&barrier);
    VkBufferImageCopy copy={.bufferOffset=texAt,.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={tw,th,1}};
    vkCmdCopyBufferToImage(cmd,buffer,images[1].image,barrier.newLayout,1,&copy);
    barrier.oldLayout=barrier.newLayout;
    barrier.newLayout=VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
    barrier.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
    barrier.dstAccessMask=VK_ACCESS_SHADER_READ_BIT;
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT,0,0,NULL,0,NULL,1,&barrier);
    VkClearValue clear={0};
    VkRenderPassBeginInfo render={INFO(RENDER_PASS_BEGIN_INFO),.renderPass=pass,.framebuffer=fb,
        .renderArea=rect,.clearValueCount=1,.pClearValues=&clear};
    vkCmdBeginRenderPass(cmd,&render,VK_SUBPASS_CONTENTS_INLINE);
    vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,pipeline);
    vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_GRAPHICS,layout,0,1,&set,0,NULL);
    VkDeviceSize zero=0;
    vkCmdBindVertexBuffers(cmd,0,1,&buffer,&zero);
    vkCmdBindIndexBuffer(cmd,buffer,indexAt,VK_INDEX_TYPE_UINT16);
    vkCmdPushConstants(cmd,layout,range.stageFlags,0,range.size,p);
    vkCmdDrawIndexed(cmd,ni,1,0,0,0);
    vkCmdEndRenderPass(cmd);
    copy.bufferOffset=readAt;copy.imageExtent=(VkExtent3D){w,h,1};
    vkCmdCopyImageToBuffer(cmd,images[0].image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,buffer,1,&copy);
    VkMemoryBarrier host={INFO(MEMORY_BARRIER),.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,NULL,0,NULL);
    CHECK(vkEndCommandBuffer(cmd));
    VkSubmitInfo submit={INFO(SUBMIT_INFO),.commandBufferCount=1,.pCommandBuffers=&cmd};
    CHECK(vkQueueSubmit(queue,1,&submit,VK_NULL_HANDLE));
    CHECK(vkQueueWaitIdle(queue));
    memcpy(out,(uint8_t*)mapped+readAt,w*h*4);
    rc=0;
done:
    if(dev){
        vkDestroyCommandPool(dev,commands,NULL);
        vkDestroyPipeline(dev,pipeline,NULL);
        vkDestroyFramebuffer(dev,fb,NULL);
        vkDestroyRenderPass(dev,pass,NULL);
        vkDestroyPipelineLayout(dev,layout,NULL);
        vkDestroyDescriptorPool(dev,pool,NULL);
        vkDestroyDescriptorSetLayout(dev,setLayout,NULL);
        vkDestroySampler(dev,sampler,NULL);
        for(int i=0;i<2;i++){
            vkDestroyShaderModule(dev,modules[i],NULL);
            vkDestroyImageView(dev,images[i].view,NULL);
            vkDestroyImage(dev,images[i].image,NULL);
            vkFreeMemory(dev,images[i].memory,NULL);
        }
        if(mapped)vkUnmapMemory(dev,mem);
        vkDestroyBuffer(dev,buffer,NULL);
        vkFreeMemory(dev,mem,NULL);
        vkDestroyDevice(dev,NULL);
    }
    if(instance)vkDestroyInstance(instance,NULL);
    return rc;
}
