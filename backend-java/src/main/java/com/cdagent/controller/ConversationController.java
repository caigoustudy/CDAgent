package com.cdagent.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.cdagent.common.ApiResponse;
import com.cdagent.entity.Conversation;
import com.cdagent.entity.Message;
import com.cdagent.mapper.ConversationMapper;
import com.cdagent.mapper.MessageMapper;
import java.util.List;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/conversations")
public class ConversationController {

    private final ConversationMapper conversationMapper;
    private final MessageMapper messageMapper;

    public ConversationController(ConversationMapper conversationMapper, MessageMapper messageMapper) {
        this.conversationMapper = conversationMapper;
        this.messageMapper = messageMapper;
    }

    @GetMapping
    public ApiResponse<List<Conversation>> list() {
        List<Conversation> list = conversationMapper.selectList(
                new LambdaQueryWrapper<Conversation>().orderByDesc(Conversation::getUpdatedAt));
        return ApiResponse.ok(list);
    }

    @GetMapping("/{id}/messages")
    public ApiResponse<List<Message>> messages(@PathVariable Long id) {
        List<Message> list = messageMapper.selectList(
                new LambdaQueryWrapper<Message>()
                        .eq(Message::getConversationId, id)
                        .orderByAsc(Message::getId));
        return ApiResponse.ok(list);
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Boolean> delete(@PathVariable Long id) {
        conversationMapper.deleteById(id);
        return ApiResponse.ok(true);
    }
}
