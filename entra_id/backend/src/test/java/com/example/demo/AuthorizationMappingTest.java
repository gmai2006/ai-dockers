package com.example.demo;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(MeController.class)
@Import({SecurityConfig.class, SecurityConfig.EntraProperties.class})
@TestPropertySource(properties = {
    "spring.security.oauth2.resourceserver.jwt.issuer-uri=https://localhost:8443/11111111-1111-1111-1111-111111111111/v2.0",
    "spring.security.oauth2.resourceserver.jwt.jwk-set-uri=https://localhost:8443/11111111-1111-1111-1111-111111111111/discovery/v2.0/keys",
    "app.entra.allowed-audiences=55555555-5555-5555-5555-555555555555",
    "app.entra.group-mappings.22222222-2222-2222-2222-222222222222=ENGINEERING"
})
class AuthorizationMappingTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void meEndpoint_succeedsWithExpectedScope_andMapsGroupToRole() throws Exception {
        mockMvc.perform(get("/api/me")
                .with(jwt().jwt(builder -> builder
                    .claim("preferred_username", "ada@contoso.local")
                    .claim("scp", "access_as_user")
                    .claim("groups", List.of("22222222-2222-2222-2222-222222222222"))
                    .claim("roles", List.of("Reader"))
                )))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("ada@contoso.local"))
            .andExpect(jsonPath("$.authorities").value(
                org.hamcrest.Matchers.containsInAnyOrder(
                    "SCOPE_access_as_user",
                    "ROLE_ENGINEERING",
                    "ROLE_READER"
                )
            ));
    }

    @Test
    void meEndpoint_returns403_whenScopeIsMissing() throws Exception {
        mockMvc.perform(get("/api/me")
                .with(jwt().jwt(builder -> builder
                    .claim("preferred_username", "ada@contoso.local")
                    .claim("scp", "other_scope")
                )))
            .andExpect(status().isForbidden());
    }

    @Test
    void engineeringEndpoint_succeeds_whenUserInEngineeringGroup() throws Exception {
        mockMvc.perform(get("/api/engineering/projects")
                .with(jwt().jwt(builder -> builder
                    .claim("groups", List.of("22222222-2222-2222-2222-222222222222"))
                )))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("Access granted to Engineering group member"));
    }

    @Test
    void engineeringEndpoint_returns403_whenUserNotInEngineeringGroup() throws Exception {
        mockMvc.perform(get("/api/engineering/projects")
                .with(jwt().jwt(builder -> builder
                    .claim("groups", List.of("99999999-9999-9999-9999-999999999999"))
                )))
            .andExpect(status().isForbidden());
    }
}
