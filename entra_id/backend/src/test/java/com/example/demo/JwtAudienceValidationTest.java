package com.example.demo;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtClaimValidator;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@TestPropertySource(properties = {
    "spring.security.oauth2.resourceserver.jwt.issuer-uri=https://localhost:8443/11111111-1111-1111-1111-111111111111/v2.0",
    "spring.security.oauth2.resourceserver.jwt.jwk-set-uri=https://localhost:8443/11111111-1111-1111-1111-111111111111/discovery/v2.0/keys",
    "app.entra.allowed-audiences=55555555-5555-5555-5555-555555555555,api://55555555-5555-5555-5555-555555555555"
})
class JwtAudienceValidationTest {

    private static final String ISSUER = "https://localhost:8443/11111111-1111-1111-1111-111111111111/v2.0";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JwtEncoder jwtEncoder;

    private String mintToken(String audience, String issuer) {
        Instant now = Instant.now();
        JwtClaimsSet claims = JwtClaimsSet.builder()
            .issuer(issuer)
            .subject("33333333-3333-3333-3333-333333333333")
            .audience(List.of(audience))
            .issuedAt(now)
            .expiresAt(now.plusSeconds(300))
            .claim("preferred_username", "ada@contoso.local")
            .claim("scp", "access_as_user")
            .build();

        return jwtEncoder.encode(JwtEncoderParameters.from(claims)).getTokenValue();
    }

    @Test
    void requestWithValidApiAudience_returns200() throws Exception {
        String token = mintToken("api://55555555-5555-5555-5555-555555555555", ISSUER);

        mockMvc.perform(get("/api/me")
                .header("Authorization", "Bearer " + token))
            .andExpect(status().isOk());
    }

    @Test
    void requestWithWrongAudience_returns401Unauthorized() throws Exception {
        String wrongAudToken = mintToken("00000003-0000-0000-c000-000000000000", ISSUER);

        mockMvc.perform(get("/api/me")
                .header("Authorization", "Bearer " + wrongAudToken))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void requestWithWrongIssuer_returns401Unauthorized() throws Exception {
        String wrongIssuerToken = mintToken("55555555-5555-5555-5555-555555555555", "https://evil-tenant.example.com/v2.0");

        mockMvc.perform(get("/api/me")
                .header("Authorization", "Bearer " + wrongIssuerToken))
            .andExpect(status().isUnauthorized());
    }

    @TestConfiguration
    static class TestJwtConfig {

        private final RSAKey rsaKey;

        TestJwtConfig() throws Exception {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            KeyPair keyPair = generator.generateKeyPair();
            this.rsaKey = new RSAKey.Builder((RSAPublicKey) keyPair.getPublic())
                .privateKey((RSAPrivateKey) keyPair.getPrivate())
                .keyID(UUID.randomUUID().toString())
                .build();
        }

        @Bean
        JwtEncoder testJwtEncoder() {
            return new NimbusJwtEncoder(new ImmutableJWKSet<>(new JWKSet(rsaKey)));
        }

        @Bean
        @Primary
        JwtDecoder testJwtDecoder(
                @Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuerUri,
                @Value("${app.entra.allowed-audiences}") List<String> allowedAudiences) throws Exception {
            NimbusJwtDecoder decoder = NimbusJwtDecoder.withPublicKey(rsaKey.toRSAPublicKey()).build();

            OAuth2TokenValidator<Jwt> withIssuer = JwtValidators.createDefaultWithIssuer(issuerUri);
            OAuth2TokenValidator<Jwt> audienceValidator = new JwtClaimValidator<>(
                "aud",
                aud -> aud != null && aud.stream().anyMatch(allowedAudiences::contains)
            );

            decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(withIssuer, audienceValidator));
            return decoder;
        }
    }
}
